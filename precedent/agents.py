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


RUNNERS = {"opencode": run_opencode, "claude-code": run_claude_code,
           "claude_code": run_claude_code}


def run_agent(agent: str, prompt: str, cwd: str | Path, model: str, timeout: int = 900,
              env: dict | None = None, session: str | None = None) -> AgentResult:
    if agent not in RUNNERS:
        raise ValueError(f"unknown agent {agent!r}; choose from {sorted(RUNNERS)}")
    return RUNNERS[agent](prompt, cwd, model, timeout=timeout, env=env, session=session)
