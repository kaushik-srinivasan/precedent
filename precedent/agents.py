"""Headless runners for coding agents.

Precedent is agent-agnostic: anything that can run a shell command or speak
MCP can use it. These adapters exist so the benchmark and the lifecycle demo
can drive real coding agents non-interactively and read back their token
usage as reported by the agent itself.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class AgentResult:
    agent: str
    model: str
    text: str = ""
    input_tokens: int = 0          # uncached prompt tokens, summed over steps
    cache_read_tokens: int = 0     # prompt tokens served from cache, summed over steps
    cache_write_tokens: int = 0
    output_tokens: int = 0
    steps: int = 0
    seconds: float = 0.0
    cost_usd: float = 0.0
    ok: bool = True
    error: str = ""
    tool_calls: list[str] = field(default_factory=list)
    session_id: str = ""           # the agent's own id for the session, to continue it later
    models_used: list[str] = field(default_factory=list)   # as the agent itself reports them

    @property
    def prompt_tokens(self) -> int:
        """Everything the model had to read, cached or not."""
        return self.input_tokens + self.cache_read_tokens + self.cache_write_tokens

    def as_dict(self) -> dict:
        d = self.__dict__.copy()
        d["prompt_tokens"] = self.prompt_tokens
        return d


def find_opencode() -> str | None:
    """Locate the OpenCode binary (``OPENCODE_BIN`` wins, then PATH)."""
    cand = os.environ.get("OPENCODE_BIN")
    if cand and Path(cand).exists():
        return cand
    return shutil.which("opencode")


def run_opencode(prompt: str, cwd: str | Path, model: str, timeout: int = 900,
                 env: dict | None = None, session: str | None = None) -> AgentResult:
    """Run one OpenCode session to completion and parse its JSON event stream.

    Every event of ``opencode run --format json`` carries the ``sessionID``; it is returned
    as ``session_id``. Pass it back as ``session`` to send a later message to the SAME
    session (``opencode run --session ID``), which keeps the earlier turns in context.
    """
    res = AgentResult(agent="opencode", model=model)
    exe = find_opencode()
    if not exe:
        res.ok, res.error = False, "opencode not found (set OPENCODE_BIN)"
        return res
    cmd = [exe, "run", "--model", model, "--format", "json", "--auto", "--dir", str(cwd)]
    if session:
        cmd += ["--session", session]
    cmd.append(prompt)
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout, stdin=subprocess.DEVNULL,
                              env={**os.environ, **(env or {})})
        out, err = proc.stdout, proc.stderr
    except subprocess.TimeoutExpired as e:
        out = e.stdout.decode("utf-8", "replace") if isinstance(e.stdout, bytes) else (e.stdout or "")
        err = "timeout"
        res.ok, res.error = False, f"timeout after {timeout}s"
    res.seconds = round(time.perf_counter() - t0, 1)
    parse_opencode_events(out, res)
    if res.steps == 0 and res.ok:
        res.ok, res.error = False, (err or out)[-400:]
    return res


def parse_opencode_events(stream: str, res: AgentResult) -> AgentResult:
    """Fold OpenCode ``--format json`` events into ``res``."""
    texts: list[str] = []
    for line in stream.splitlines():
        line = line.strip()
        if not line.startswith("{"):
            continue
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        part = ev.get("part") or {}
        kind = ev.get("type")
        if not res.session_id:
            res.session_id = str(ev.get("sessionID") or part.get("sessionID") or "")
        if kind == "text":
            texts.append(part.get("text", ""))
        elif kind == "tool_use":
            res.tool_calls.append(str(part.get("tool", "")))
        elif kind == "step_finish":
            tok = part.get("tokens") or {}
            cache = tok.get("cache") or {}
            res.steps += 1
            res.input_tokens += int(tok.get("input", 0))
            res.output_tokens += int(tok.get("output", 0)) + int(tok.get("reasoning", 0))
            res.cache_read_tokens += int(cache.get("read", 0))
            res.cache_write_tokens += int(cache.get("write", 0))
            res.cost_usd += float(part.get("cost", 0) or 0)
        elif kind == "error":
            res.ok = False
            res.error = json.dumps(ev.get("error") or ev)[:400]
    res.text = "\n".join(t for t in texts if t).strip()
    return res


def claude_code_env(env: dict | None = None) -> dict:
    """The environment for a headless Claude Code run: the caller's, without the variables
    an enclosing Claude Code session sets for its own children (session id, sockets), so a
    run started from inside such a session is a session of its own."""
    base = {k: v for k, v in os.environ.items()
            if not (k == "CLAUDECODE" or k.startswith("CLAUDE_CODE_") or k == "CLAUDE_PID")}
    base.setdefault("DISABLE_AUTOUPDATER", "1")    # a run must not reinstall the tool under itself
    return {**base, **(env or {})}


def run_claude_code(prompt: str, cwd: str | Path, model: str = "haiku", timeout: int = 900,
                    env: dict | None = None, session: str | None = None) -> AgentResult:
    """Run one headless Claude Code session (``claude -p``).

    Uses whatever credentials Claude Code is configured with; if that is an
    API key, the run is billed to it.

    The JSON result carries the ``session_id``; pass it back as ``session`` to send a later
    message to the SAME session (``claude -p --resume ID``, started in the same directory),
    which keeps the earlier turns in context.

    Only the project's own settings and instruction files are loaded (``--setting-sources
    project,local --strict-mcp-config``): the workspace's ``CLAUDE.md`` is read by the tool
    itself, the user's global ``~/.claude`` instructions, hooks and MCP servers are not, so a
    run does not depend on whose machine it is. Set ``PRECEDENT_CLAUDE_USER_SETTINGS=1`` to
    load them as an interactive session would. The prompt goes in on standard input.
    """
    res = AgentResult(agent="claude-code", model=model)
    exe = shutil.which("claude")
    if not exe:
        res.ok, res.error = False, "claude not found on PATH"
        return res
    cmd = [exe, "-p", "--model", model, "--output-format", "json",
           "--permission-mode", "acceptEdits", "--allowedTools", "Read,Edit,Write,Glob,Grep,Bash"]
    if os.environ.get("PRECEDENT_CLAUDE_USER_SETTINGS") != "1":
        cmd += ["--setting-sources", "project,local", "--strict-mcp-config"]
    if session:
        cmd += ["--resume", session]
    t0 = time.perf_counter()
    try:
        proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True, encoding="utf-8",
                              errors="replace", timeout=timeout, input=prompt,
                              env=claude_code_env(env))
    except subprocess.TimeoutExpired:
        res.ok, res.error = False, f"timeout after {timeout}s"
        res.seconds = round(time.perf_counter() - t0, 1)
        return res
    res.seconds = round(time.perf_counter() - t0, 1)
    return parse_claude_code_result(proc.stdout, res, proc.stderr)


def parse_claude_code_result(stdout: str, res: AgentResult, stderr: str = "") -> AgentResult:
    """Fold the one JSON object of ``claude -p --output-format json`` into ``res``."""
    try:
        data = json.loads(stdout[stdout.index("{"):])
    except ValueError:
        res.ok, res.error = False, (stderr or stdout)[-400:]
        return res
    usage = data.get("usage") or {}
    res.text = str(data.get("result", ""))
    res.session_id = str(data.get("session_id") or "")
    res.models_used = sorted(data.get("modelUsage") or {})
    res.input_tokens = int(usage.get("input_tokens", 0))
    res.cache_read_tokens = int(usage.get("cache_read_input_tokens", 0))
    res.cache_write_tokens = int(usage.get("cache_creation_input_tokens", 0))
    res.output_tokens = int(usage.get("output_tokens", 0))
    res.steps = int(data.get("num_turns", 0))
    res.cost_usd = float(data.get("total_cost_usd", 0) or 0)
    res.ok = not data.get("is_error", False)
    if not res.ok:
        res.error = res.text[:400]
    return res


# ---------------------------------------------------------------------- Aider
AIDER_HISTORY = ".aider.chat.history.md"
# The flags of the recorded two-tools take (demo/transcripts/two_tools_live.json): one model
# for everything, whole-file edits, no git, no questions, no repository map, plain output.
AIDER_FLAGS = ("--edit-format", "whole", "--no-git", "--yes-always", "--no-auto-commits",
               "--no-show-model-warnings", "--no-check-update", "--no-show-release-notes",
               "--analytics-disable", "--no-pretty", "--no-fancy-input", "--no-stream",
               "--no-suggest-shell-commands", "--no-detect-urls", "--map-tokens", "0")
AIDER_KEYS = ("GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GEMINI_API_KEY", "OPENAI_API_KEY",
              "ANTHROPIC_API_KEY", "XAI_API_KEY", "GROK_API_KEY", "PERPLEXITY_API_KEY",
              "OPENROUTER_API_KEY", "DEEPSEEK_API_KEY")


def find_aider() -> str | None:
    """``PRECEDENT_AIDER`` (a path), else PATH, else the per-user uv install of the demo."""
    exe = os.environ.get("PRECEDENT_AIDER") or shutil.which("aider")
    if exe:
        return exe
    cand = Path(os.environ.get("LOCALAPPDATA") or Path.home()) / "precedent-demo/uv/bin/aider.exe"
    return str(cand) if cand.is_file() else None


def aider_session_id(cwd: str | Path) -> str:
    """Aider has no session id. A session is its chat history file, which Aider only ever
    appends to; the id is a hash of the start of that file (the time Aider stamped on the
    first run and the first message), so it stays the same while the file grows and changes
    when the file is replaced. Empty when there is no history."""
    import hashlib

    f = Path(cwd) / AIDER_HISTORY
    if not f.is_file():
        return ""
    head = f.read_bytes()[:256]
    return "aider-" + hashlib.sha256(head).hexdigest()[:16] if head.strip() else ""


def aider_command(exe: str, model: str, message_file: str | Path, files: list[str] | None = None,
                  restore: bool = False, env_file: str | Path | None = None) -> list[str]:
    cmd = [exe, "--model", model, "--weak-model", model, *AIDER_FLAGS,
           "--message-file", str(message_file)]
    if env_file:
        cmd += ["--env-file", str(env_file)]
    if restore:
        cmd.append("--restore-chat-history")
    return cmd + list(files or [])


def _aider_tokens(text: str) -> int:
    text = text.replace(",", "").lower()
    mult = 1000 if text.endswith("k") else 1_000_000 if text.endswith("m") else 1
    return int(float(text.rstrip("km")) * mult)


def parse_aider_output(stdout: str, res: AgentResult, returncode: int = 0) -> AgentResult:
    """Fold Aider's plain output into ``res``. Aider prints one ``Tokens:`` line per model
    reply; a run with none got no reply (a cap, an outage, a bad key). The dollar figure on
    that line is Aider's estimate from list prices, not a charge, and is not taken."""
    import re

    res.text = stdout.strip()[-4000:]
    for m in re.finditer(r"Tokens: ([\d.,]+[kKmM]?) sent(?:, ([\d.,]+[kKmM]?) cache write)?"
                         r"(?:, ([\d.,]+[kKmM]?) cache hit)?, ([\d.,]+[kKmM]?) received", stdout):
        res.steps += 1
        res.input_tokens += _aider_tokens(m.group(1))
        res.cache_write_tokens += _aider_tokens(m.group(2) or "0")
        res.cache_read_tokens += _aider_tokens(m.group(3) or "0")
        res.output_tokens += _aider_tokens(m.group(4))
    res.models_used = sorted(set(re.findall(r"(?m)^(?:Main model|Model): (\S+)", stdout)))
    # what Aider says it loaded by itself (its announcement lines), for the delivery evidence
    res.tool_calls = ["read-only:" + x.replace("\\", "/") for x in
                      re.findall(r"(?m)^Added (.+?) to the chat \(read-only\)\.", stdout)]
    res.ok = returncode == 0 and res.steps > 0
    if not res.ok:
        errs = re.findall(r"litellm\.\w+(?:Error|Exception)[^\n]*", stdout)
        res.error = (errs[-1] if errs else f"exit {returncode}, no model reply: "
                     + stdout.strip()[-300:])[:400]
    return res


def run_aider(prompt: str, cwd: str | Path, model: str, timeout: int = 900,
              env: dict | None = None, session: str | None = None,
              files: list[str] | None = None) -> AgentResult:
    """Run Aider once with one message (``--message-file``), then it exits.

    ``files``: the files Aider may write (it edits only files it was given). ``session``:
    the id ``aider_session_id`` gave after an earlier run in the same directory; the run is
    then started with ``--restore-chat-history``, so Aider itself reads its stored history
    of that conversation back before the new message. A history file that is missing or was
    replaced is an error, not a new session.

    The model key comes from the env file named by ``PRECEDENT_AIDER_ENV_FILE`` (Aider's own
    ``--env-file``); provider keys in the caller's environment are not passed on, so the run
    uses that file's key and no other. Aider loads ``.aider.conf.yml`` from the working
    directory by itself (and from the home directory, if one is there).
    """
    import tempfile

    res = AgentResult(agent="aider", model=model)
    exe = find_aider()
    if not exe:
        res.ok, res.error = False, "aider not found (PRECEDENT_AIDER, PATH or the uv install)"
        return res
    hist = Path(cwd) / AIDER_HISTORY
    before = hist.read_bytes() if hist.is_file() else b""
    if session and aider_session_id(cwd) != session:
        res.ok, res.error = False, "the chat history of that session is missing or was replaced"
        return res
    child = {k: v for k, v in {**os.environ, **(env or {})}.items() if k not in AIDER_KEYS}
    env_file = os.environ.get("PRECEDENT_AIDER_ENV_FILE")
    fd, msg = tempfile.mkstemp(prefix="precedent-aider-", suffix=".md")
    t0 = time.perf_counter()
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(prompt)
        cmd = aider_command(exe, model, msg, files, restore=bool(session),
                            env_file=Path(env_file).resolve() if env_file else None)
        proc = subprocess.run(cmd, cwd=str(cwd), capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=timeout,
                              stdin=subprocess.DEVNULL, env=child)
    except subprocess.TimeoutExpired:
        res.ok, res.error = False, f"timeout after {timeout}s"
        res.seconds = round(time.perf_counter() - t0, 1)
        return res
    finally:
        try:
            os.unlink(msg)
        except OSError:
            pass
    res.seconds = round(time.perf_counter() - t0, 1)
    parse_aider_output((proc.stdout or "") + (proc.stderr or ""), res, proc.returncode)
    after = hist.read_bytes() if hist.is_file() else b""
    if session and not (after.startswith(before) and len(after) > len(before)):
        res.ok, res.error = False, "Aider did not continue the stored chat history"
    else:
        res.session_id = aider_session_id(cwd)
    return res


RUNNERS = {"opencode": run_opencode, "claude-code": run_claude_code,
           "claude_code": run_claude_code, "aider": run_aider}


def run_agent(agent: str, prompt: str, cwd: str | Path, model: str, timeout: int = 900,
              env: dict | None = None, session: str | None = None, **kw) -> AgentResult:
    if agent not in RUNNERS:
        raise ValueError(f"unknown agent {agent!r}; choose from {sorted(RUNNERS)}")
    return RUNNERS[agent](prompt, cwd, model, timeout=timeout, env=env, session=session, **kw)
