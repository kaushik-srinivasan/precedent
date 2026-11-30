"""Minimal Meko client: MCP (streamable HTTP, JSON-RPC) over the stdlib.

Meko has no released Python SDK, so this speaks MCP directly to
``https://mcp.mekodata.ai/mcp``. Every call is appended to a local JSONL
usage ledger so a Free-tier account (one-time quotas) is never drained by
accident, and so benchmark numbers can be audited call by call.
"""
from __future__ import annotations

import base64
import hashlib
import json
import os
import time
import urllib.error
import urllib.request
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DEFAULT_URL = "https://mcp.mekodata.ai/mcp"
USER_AGENT = "precedent/0.1 (+meko-mcp)"

# Free-tier meters (one-time allowances) -> the tools that consume them.
METERS = {
    "context_search": "context_searches",
    "memory_search": "memory_searches",
    "knowledgebase_search": "kb_searches",
    "conversation_add_message": "conversation_turns",
    "memory_add": "memory_adds",
    "selflearning_verify": "context_searches",
}


class MekoError(RuntimeError):
    """A Meko tool call failed (transport, auth, quota, or tool error)."""

    def __init__(self, message: str, payload: Any = None):
        super().__init__(message)
        self.payload = payload


def load_env(path: str | os.PathLike | None = None) -> dict[str, str]:
    """Read KEY=VALUE pairs from a .env-style file into ``os.environ``.

    Existing environment variables win. Returns the keys found in the file.
    """
    out: dict[str, str] = {}
    candidates = [path] if path else [".env", ".meko.env", "../.meko.env"]
    for cand in candidates:
        if not cand:
            continue
        p = Path(cand)
        if not p.is_file():
            continue
        for line in p.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            k, v = k.strip(), v.strip().strip("\"'")
            os.environ.setdefault(k, v)
            out[k] = os.environ[k]
    return out


@dataclass
class MekoClient:
    """Thin, dependency-free MCP client for Meko Cloud or a local Meko."""

    api_key: str
    datapack_id: str | None = None
    agent_id: str = "precedent"
    url: str = DEFAULT_URL
    usage_log: Path | None = None
    timeout: float = 90.0
    conversation_id: str | None = None  # default trace to nest calls under
    _id: int = field(default=0, repr=False)
    _initialized: bool = field(default=False, repr=False)
    _session: str | None = field(default=None, repr=False)

    @classmethod
    def from_env(cls, **overrides: Any) -> "MekoClient":
        load_env(os.environ.get("PRECEDENT_ENV"))
        key = os.environ.get("MEKO_API_KEY")
        if not key:
            raise MekoError("MEKO_API_KEY is not set (see .env.example)")
        kw: dict[str, Any] = dict(
            api_key=key,
            datapack_id=os.environ.get("MEKO_DATAPACK_ID") or None,
            url=os.environ.get("MEKO_MCP_URL", DEFAULT_URL),
            agent_id=os.environ.get("PRECEDENT_AGENT_ID", "precedent"),
        )
        log = os.environ.get("PRECEDENT_USAGE_LOG", ".precedent/usage.jsonl")
        if log:
            kw["usage_log"] = Path(log)
        kw.update(overrides)
        return cls(**kw)

    def as_agent(self, agent_id: str) -> "MekoClient":
        """A client for another agent identity on the same datapack."""
        return MekoClient(api_key=self.api_key, datapack_id=self.datapack_id,
                          agent_id=agent_id, url=self.url, usage_log=self.usage_log,
                          timeout=self.timeout, conversation_id=None)

    # ------------------------------------------------------------------ rpc
    def _post(self, body: dict) -> dict | None:
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "User-Agent": USER_AGENT,
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
        }
        if self._session:
            headers["Mcp-Session-Id"] = self._session
        req = urllib.request.Request(
            self.url, data=json.dumps(body).encode(), headers=headers, method="POST"
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                self._session = resp.headers.get("Mcp-Session-Id") or self._session
                ctype = resp.headers.get("Content-Type", "")
                raw = resp.read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:  # pragma: no cover - network
            detail = e.read().decode("utf-8", "replace")[:400]
            raise MekoError(f"HTTP {e.code} from Meko: {detail}") from None
        except (urllib.error.URLError, TimeoutError) as e:  # pragma: no cover - network
            raise MekoError(f"cannot reach Meko at {self.url}: {e}") from None
        if not raw.strip():
            return None
        if "event-stream" in ctype:
            last = None
            for line in raw.splitlines():
                if line.startswith("data:"):
                    last = json.loads(line[5:].strip())
            return last
        return json.loads(raw)

    def _rpc(self, method: str, params: dict | None = None, notify: bool = False):
        body: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if params is not None:
            body["params"] = params
        if not notify:
            self._id += 1
            body["id"] = self._id
        return self._post(body)

    def _ensure_init(self) -> None:
        if self._initialized:
            return
        self._rpc(
            "initialize",
            {
                "protocolVersion": "2025-03-26",
                "capabilities": {},
                "clientInfo": {"name": "precedent", "version": "0.1.0"},
            },
        )
        self._rpc("notifications/initialized", {}, notify=True)
        self._initialized = True

    def list_tools(self) -> list[dict]:
        self._ensure_init()
        return (self._rpc("tools/list", {}) or {}).get("result", {}).get("tools", [])

    def call(self, tool: str, **args: Any) -> Any:
        """Call one Meko MCP tool and return its decoded result.

        ``datapack_id`` is filled in from the client when the caller omits
        it. ``None`` arguments are dropped. Raises :class:`MekoError` on a
        transport error, an MCP error, or an error-shaped tool result.
        """
        self._ensure_init()
        args = {k: v for k, v in args.items() if v is not None}
        if self.datapack_id and "datapack_id" not in args and not tool.startswith("project_"):
            args["datapack_id"] = self.datapack_id
        if "conversation_id" not in args and tool != "conversation_create":
            # Meko nests every call under a conversation trace; open one lazily.
            if not self.conversation_id:
                self.conversation_id = self.new_conversation("precedent session")
            args["conversation_id"] = self.conversation_id
        t0 = time.perf_counter()
        ok = False
        try:
            resp = self._rpc("tools/call", {"name": tool, "arguments": args}) or {}
            if "error" in resp:
                raise MekoError(f"{tool}: {resp['error'].get('message')}", resp["error"])
            result = resp.get("result", {})
            data = _decode(result)
            if result.get("isError") or _is_error_payload(data):
                raise MekoError(f"{tool} failed: {_short(data)}", data)
            ok = True
            return data
        finally:
            self._log(tool, round((time.perf_counter() - t0) * 1000), ok)

    # ---------------------------------------------------------------- usage
    def _log(self, tool: str, ms: int, ok: bool) -> None:
        if not self.usage_log:
            return
        self.usage_log.parent.mkdir(parents=True, exist_ok=True)
        rec = {"ts": round(time.time(), 3), "tool": tool, "ms": ms, "ok": ok,
               "meter": METERS.get(tool), "agent": self.agent_id}
        with self.usage_log.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec) + "\n")

    def usage(self) -> dict[str, int]:
        """Metered calls made so far, according to the local ledger."""
        out: dict[str, int] = {}
        if self.usage_log and self.usage_log.is_file():
            for line in self.usage_log.read_text(encoding="utf-8").splitlines():
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                if rec.get("meter"):
                    out[rec["meter"]] = out.get(rec["meter"], 0) + 1
        return out

    # ----------------------------------------------------------- shortcuts
    def new_conversation(self, title: str, metadata: dict | None = None,
                         session_id: str | None = None) -> str:
        res = self.call(
            "conversation_create",
            agent_id=self.agent_id,
            title=title,
            session_id=session_id,
            metadata=json.dumps(metadata) if metadata else None,
        )
        cid = find_key(res, "conversation_id") or find_key(res, "id")
        if not cid:
            raise MekoError(f"conversation_create returned no id: {_short(res)}", res)
        return str(cid)

    def upload_knowledge(self, path: Path, conversation_id: str) -> dict:
        """Upload one file to the datapack knowledge base (presigned POST)."""
        data = Path(path).read_bytes()
        digest = hashlib.sha256(data).hexdigest()
        res = self.call(
            "knowledgebase_upload_document",
            filename=Path(path).name,
            size=len(data),
            content_hash=digest,
            content_head_base64=base64.b64encode(data[:3072]).decode(),
            conversation_id=conversation_id,
            agent_id=self.agent_id,
        )
        info = res.get("data", res) if isinstance(res, dict) else {}
        if not info.get("already_uploaded") and info.get("url"):
            multipart_post(info["url"], info.get("fields") or {}, Path(path).name, data)
        return info

    def put_artifact(self, filename: str, content: bytes, content_type: str,
                     conversation_id: str) -> str:
        res = self.call(
            "artifact_put",
            filename=filename,
            content_base64=base64.b64encode(content).decode(),
            content_type=content_type,
            conversation_id=conversation_id,
            agent_id=self.agent_id,
        )
        return str(find_key(res, "content_hash") or hashlib.sha256(content).hexdigest())


# ------------------------------------------------------------------ helpers
def _decode(result: dict) -> Any:
    sc = result.get("structuredContent")
    if isinstance(sc, dict):
        return _unwrap(sc["result"]) if set(sc.keys()) == {"result"} else sc
    texts = [c.get("text", "") for c in result.get("content", []) if c.get("type") == "text"]
    return _unwrap("\n".join(texts))


def _unwrap(blob: Any) -> Any:
    """Meko returns JSON as text, sometimes encoded twice; peel both layers."""
    for _ in range(2):
        if not isinstance(blob, str):
            break
        try:
            blob = json.loads(blob)
        except ValueError:
            break
    return blob


def _is_error_payload(data: Any) -> bool:
    if not isinstance(data, dict):
        return False
    if data.get("error") and not data.get("results"):
        return True
    return data.get("status") == "error"


def _short(data: Any, n: int = 300) -> str:
    s = data if isinstance(data, str) else json.dumps(data, default=str)
    return s[:n]


def find_key(obj: Any, key: str) -> Any:
    """Depth-first search for ``key`` in nested dict/list tool results."""
    if isinstance(obj, dict):
        if key in obj and obj[key] not in (None, ""):
            return obj[key]
        for v in obj.values():
            hit = find_key(v, key)
            if hit not in (None, ""):
                return hit
    elif isinstance(obj, list):
        for v in obj:
            hit = find_key(v, key)
            if hit not in (None, ""):
                return hit
    return None


def multipart_post(url: str, fields: dict, filename: str, data: bytes) -> None:
    """POST ``data`` to a presigned storage URL as multipart/form-data."""
    boundary = "----precedent" + uuid.uuid4().hex
    parts: list[bytes] = []
    for k, v in fields.items():
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode()
        )
    parts.append(
        (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{filename}"\r\n'
         "Content-Type: application/octet-stream\r\n\r\n").encode() + data + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode())
    req = urllib.request.Request(
        url, data=b"".join(parts), method="POST",
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}",
                 "User-Agent": USER_AGENT},
    )
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            resp.read()
    except urllib.error.HTTPError as e:  # pragma: no cover - network
        raise MekoError(f"knowledge upload rejected by storage: HTTP {e.code} "
                        f"{e.read().decode('utf-8', 'replace')[:300]}") from None
