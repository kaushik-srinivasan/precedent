"""An in-process stand-in for Meko, for tests and ``--offline`` runs.

It implements the subset of Meko MCP tools Precedent uses, with the same
argument names and result shapes observed from Meko Cloud. Retrieval is a
plain keyword-overlap score, so offline results are illustrative only; every
number in docs/METRICS.md comes from the real service.
"""
from __future__ import annotations

import hashlib
import json
import re
import uuid
from pathlib import Path
from typing import Any

from .meko import MekoError

_WORD = re.compile(r"[a-z0-9_]{3,}")
_STOP = {"the", "and", "for", "with", "that", "this", "from", "are", "use", "must", "not", "never",
         "every", "all", "any", "through", "team", "decision", "decisions", "applies", "active",
         "change", "apply", "add", "new", "should", "how", "what", "our", "ledgerline", "file",
         "files", "when", "whenever", "code", "into", "than", "then", "will", "have", "has",
         "its", "one", "can", "each", "such", "before", "after", "only", "also", "which"}


def _words(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if w not in _STOP}


def _score(query: str, text: str) -> float:
    q, t = _words(query), _words(text)
    if not q or not t:
        return 0.0
    return len(q & t) / (len(q) ** 0.5 * len(t) ** 0.5)


class FakeMeko:
    def __init__(self, agent_id: str = "precedent", _state: dict | None = None):
        self.agent_id = agent_id
        self.datapack_id = "offline-datapack"
        self.conversation_id: str | None = None
        self.extract_echoes = False
        self.s = _state if _state is not None else {
            "memories": {}, "promoted": {}, "chunks": [], "conversations": {}, "artifacts": {},
            "search_log": [], "calls": []}

    def as_agent(self, agent_id: str) -> "FakeMeko":
        other = FakeMeko(agent_id, self.s)
        other.extract_echoes = self.extract_echoes
        return other

    def usage(self) -> dict[str, int]:
        out: dict[str, int] = {}
        for tool in self.s["calls"]:
            out[tool] = out.get(tool, 0) + 1
        return out

    # ------------------------------------------------------------ shortcuts
    def new_conversation(self, title: str, metadata: dict | None = None,
                         session_id: str | None = None) -> str:
        return self.call("conversation_create", agent_id=self.agent_id, title=title,
                         metadata=json.dumps(metadata or {}), session_id=session_id)["conversation_id"]

    def upload_knowledge(self, path: Path, conversation_id: str) -> dict:
        text = Path(path).read_text(encoding="utf-8")
        digest = hashlib.sha256(text.encode()).hexdigest()
        key = f"offline/{digest}/{Path(path).name}"
        if any(c["key"] == key for c in self.s["chunks"]):
            return {"key": key, "already_uploaded": True}
        title = (re.search(r"(?m)^# (.+)$", text) or [None, Path(path).stem])[1]
        for i, block in enumerate(re.split(r"(?m)^(?=## )", text)):
            head = (re.match(r"## (.+)", block) or [None, "Overview"])[1]
            body = re.sub(r"(?m)^#+ .*$", "", block).strip()
            if body:
                self.s["chunks"].append({"key": key, "id": f"{digest[:8]}-{i}",
                                         "document_id": digest[:16],
                                         "chunk_text": f"Section: {title} > {head}\n\n{body}"})
        self.s["calls"].append("knowledgebase_upload_document")
        return {"key": key, "already_uploaded": False}

    def put_artifact(self, filename: str, content: bytes, content_type: str,
                     conversation_id: str) -> str:
        digest = hashlib.sha256(content).hexdigest()
        self.s["artifacts"][digest] = {"filename": filename, "content": content,
                                       "content_type": content_type}
        self.s["calls"].append("artifact_put")
        return digest

    # ----------------------------------------------------------------- call
    def call(self, tool: str, **a: Any) -> Any:
        a = {k: v for k, v in a.items() if v is not None}
        self.s["calls"].append(tool)
        fn = getattr(self, "_" + tool, None)
        if fn is None:
            raise MekoError(f"{tool} is not implemented by the offline fake")
        return fn(a)

    def _conversation_create(self, a):
        cid = a.get("session_id") or uuid.uuid4().hex
        self.s["conversations"].setdefault(cid, {
            "id": cid, "agent_id": a.get("agent_id"), "title": a.get("title"),
            "metadata": a.get("metadata"), "messages": [], "token_usage": []})
        return {"conversation_id": cid}

    def _conversation_add_message(self, a):
        conv = self._conv(a["conversation_id"])
        mid = uuid.uuid4().hex
        conv["messages"].append({"message_id": mid, "input": a["input"], "output": a["output"],
                                 "reasoning": a.get("reasoning"), "plan": a.get("plan"),
                                 "metadata": a.get("metadata"), "agent_id": a.get("agent_id")})
        if self.extract_echoes:
            # the real service extracts memories from each saved user turn
            eid = str(uuid.uuid4())
            self.s["memories"][eid] = {"id": eid, "memory": "User requests: " + a["input"][:300],
                                       "metadata": {}, "agent_id": a.get("agent_id")}
        return {"status": "accepted", "message_id": mid, "conversation_id": conv["id"]}

    def _conversation_get(self, a):
        conv = dict(self._conv(a["conversation_id"]))
        conv["message_count"] = len(conv["messages"])
        return conv

    def _conversation_list(self, a):
        return {"conversations": [{k: c[k] for k in ("id", "agent_id", "title")}
                                  for c in self.s["conversations"].values()]}

    def _memory_get_by_id(self, a):
        return self.s["memories"].get(a["memory_id"]) or {}

    def _track_token_usage(self, a):
        self._conv(a["conversation_id"])["token_usage"].append(
            {k: a.get(k) for k in ("name", "input_tokens", "output_tokens", "model")})
        return {"recorded": True}

    def _conv(self, cid: str) -> dict:
        if cid not in self.s["conversations"]:
            raise MekoError(f"conversation {cid} not found")
        return self.s["conversations"][cid]

    def _memory_add(self, a):
        mid = str(uuid.uuid4())
        meta = json.loads(a["metadata"]) if a.get("metadata") else {}
        self.s["memories"][mid] = {"id": mid, "memory": a["text"], "metadata": meta,
                                   "agent_id": a.get("agent_id") or self.agent_id}
        return {"results": [{"id": mid, "memory": a["text"], "event": "ADD"}]}

    def _memory_update(self, a):
        if a["memory_id"] not in self.s["memories"]:
            raise MekoError("memory not found")
        self.s["memories"][a["memory_id"]]["memory"] = a["text"]
        return {"message": "Memory updated successfully!"}

    def _memory_delete_by_id(self, a):
        if self.s["memories"].pop(a["memory_id"], None) is None:
            raise MekoError("memory not found")
        return {"message": "Memory deleted successfully!"}

    def _memory_promote(self, a):
        done, missing = [], []
        for mid in a["memory_ids"]:
            mem = self.s["memories"].pop(mid, None)
            if mem is None:
                missing.append(mid)
                continue
            self.s["promoted"][mid] = mem
            self.s["chunks"].append({"key": f"promoted/{mid}", "id": mid, "document_id": mid,
                                     "chunk_text": mem["memory"], "promoted": True,
                                     "metadata_filters": {"source": "memory", "memory_id": mid}})
            done.append(mid)
        return {"inserted_ids": done, "updated_ids": [], "not_found_ids": missing}

    def _memory_get_all(self, a):
        if a.get("promoted"):
            return {"promoted_memories": [{"id": m["id"], "data": m["memory"]}
                                          for m in self.s["promoted"].values()]}
        mems = [{"id": m["id"], "data": m["memory"], "agent_id": m["agent_id"]}
                for m in self.s["memories"].values()]
        return {"memories": mems, "total": len(mems), "page": 1, "total_pages": 1}

    def _search_memories(self, query: str, limit: int) -> list[dict]:
        hits = [dict(m, score=round(_score(query, m["memory"]), 4))
                for m in self.s["memories"].values()]
        hits = [h for h in hits if h["score"] > 0.08]
        return sorted(hits, key=lambda h: -h["score"])[:limit]

    def _search_chunks(self, query: str, limit: int) -> list[dict]:
        hits = [dict(c, rerank_score=round(min(1.0, 2.2 * _score(query, c["chunk_text"])), 4))
                for c in self.s["chunks"]]
        hits = [h for h in hits if h["rerank_score"] > 0.2]
        return sorted(hits, key=lambda h: -h["rerank_score"])[:limit]

    def _memory_search(self, a):
        return {"results": self._search_memories(a["query"], int(a.get("limit", 10)))}

    def _knowledgebase_search(self, a):
        res = self._search_chunks(a["query"], int(a.get("limit", 10)))
        return {"results": res, "count": len(res)}

    def _knowledgebase_delete_document(self, a):
        keep = [c for c in self.s["chunks"] if c.get("document_id") != a["document_id"]
                or c.get("promoted")]
        if len(keep) == len(self.s["chunks"]):
            raise MekoError("document not found")
        removed = len(self.s["chunks"]) - len(keep)
        self.s["chunks"] = keep
        return {"deleted": True, "document_id": a["document_id"], "chunks_removed": removed}

    def _context_search(self, a):
        limit = int(a.get("limit", 10))
        mem = self._search_memories(a["query"], limit)
        # like the real service, the combined search does not surface promoted memories
        kb = [k for k in self._search_chunks(a["query"], limit + 5) if not k.get("promoted")][:limit]
        best = max([2.2 * m["score"] for m in mem] + [k["rerank_score"] for k in kb] + [0.0])
        best = min(best, 1.0)
        band = "high" if best >= 0.75 else "mid" if best >= 0.5 else "low"
        log_id = str(uuid.uuid4())
        if not a.get("verify"):
            self.s["search_log"].append({"id": log_id, "query": a["query"], "band": band,
                                         "best_score": round(best, 4),
                                         "prompt": a.get("prompt"), "agent_id": a.get("agent_id"),
                                         "reason": None if band == "high" else "weak_match"})
        return {"results": {"memory": mem, "knowledge_base": kb,
                            "conversation": {"hits": [], "thread": []}},
                "match_quality": band, "agent_hint": f"offline fake: best score {best:.2f}",
                "token_savings": {}}

    def _selflearning_status(self, a):
        log = self.s["search_log"]
        high = sum(1 for r in log if r["band"] == "high")
        todo = [] if high == len(log) else [{"id": "add_context", "state": "todo",
                                             "title": "Add context for searches that found little"}]
        return {"quality": {"pct": round(100 * high / len(log)) if log else None,
                            "searches": len(log), "high": high},
                "open_fixes": [t["id"] for t in todo], "todos": todo,
                "breakdown": {"by_band": {b: sum(1 for r in log if r["band"] == b)
                                          for b in ("high", "mid", "low")}}}

    def _selflearning_query_log(self, a):
        band = a.get("band", "low")
        rows = [r for r in reversed(self.s["search_log"]) if band == "all" or r["band"] == band]
        return {"rows": rows, "total": len(rows)}

    def _selflearning_verify(self, a):
        row = next((r for r in self.s["search_log"] if r["id"] == a.get("log_id")), None)
        if row is None:
            raise MekoError("not_found")
        after = self._context_search({"query": row["query"], "verify": True})
        mem = after["results"]["memory"]
        kb = after["results"]["knowledge_base"]
        best = min(1.0, max([2.2 * m["score"] for m in mem] + [k["rerank_score"] for k in kb]
                            + [0.0]))
        outcome = "improved" if best > row["best_score"] + 1e-9 else "no_change"
        return {"outcome": outcome, "before": {"best_score": row["best_score"], "band": row["band"]},
                "after": {"best_score": round(best, 4), "band": after["match_quality"]},
                "indexing": False}

    def _datapack_describe(self, a):
        return {"datapack_id": self.datapack_id, "datapack_name": "offline",
                "memory_count": len(self.s["memories"]),
                "collective_memory_count": len(self.s["promoted"]),
                "knowledge_chunk_count": len(self.s["chunks"])}

    def _artifact_get(self, a):
        art = self.s["artifacts"].get(a["content_hash"])
        if not art:
            raise MekoError("artifact not found")
        return {"filename": art["filename"], "content": art["content"].decode("utf-8", "replace")}
