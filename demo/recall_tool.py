"""Experiment 5, second pass: the recall notice is delivered by the coding tool itself.

In the first pass (``demo.recall_story``) the runner fetched the Precedent brief and the
recall notice and put them at the top of the prompt. Here the runner sends the SAME prompt
to both arms and never touches Precedent on a session's behalf. What reaches a session
comes from that tool's own mechanism:

    claude_code   the real ``UserPromptSubmit`` hook, installed in the workspace's
                  ``.claude/settings.json`` (project settings). Claude Code runs
                  ``python -m precedent.hook`` before each prompt and adds what it prints
                  to the context: the brief at step 1, the recall notice at step 2.
    opencode      the Precedent MCP server, configured in the workspace's ``opencode.json``,
                  and an instruction in the workspace's ``AGENTS.md`` to call
                  ``precedent_brief`` before working. Nothing arrives unless the model
                  makes the call.

    aider         (Experiment 5b) Aider has no prompt hook and no MCP client. What it has
                  is ``read:`` in the workspace's ``.aider.conf.yml``: files it adds,
                  read-only, to every message by itself. The recall arm's file is
                  ``PRECEDENT.md``, written by ``python -m precedent.hook --file`` (the
                  hook's own code, as a command). Nothing in Aider starts that command, so
                  the runner starts it before each step: the brief before step 1, the recall
                  notice alone before step 2. The delivery path is therefore "a file loaded
                  by the tool, refreshed by a Precedent command", not a hook.

The rules-file arm is as registered: the workspace's native rules file (``CLAUDE.md`` or
``AGENTS.md``) holds the fifteen old rules, and no hook or MCP server is installed. Aider
loads no rules file unless its configuration names one, so there the rules file is
``CONVENTIONS.md`` (the name Aider's documentation uses), named under ``read:`` in the same
way, and the recall arm's workspace has no rules file at all.

Phases (each can be stopped and started again; state is in DIR/sessions.json):

    python -m demo.recall_tool setup DIR
    python -m demo.recall_tool step1 DIR --tool claude_code --model MODEL [--only D41]
    python -m demo.recall_tool reverse DIR [--only D41]
    python -m demo.recall_tool step2 DIR --tool claude_code --model MODEL [--only D41]
    python -m demo.recall_tool report

Experiment 5b (its own ledger schema, run label and result file, so nothing of the runs
above is touched; ``--first N`` takes the first N decisions in the registered order;
``PRECEDENT_TURN_BUDGET`` is the most Meko conversation turns the run may use, counted from
its ``setup`` in the local usage ledger):

    python -m demo.recall_tool setup DIR --tool aider
    python -m demo.recall_tool step1 DIR --tool aider --model gemini/MODEL --first 8 --attempts 3
    python -m demo.recall_tool reverse DIR --first 8
    python -m demo.recall_tool step2 DIR --tool aider --model gemini/MODEL --first 8 --attempts 3
    python -m demo.recall_tool report --tool aider

One store serves every tool: the decisions are recorded once and reversed once, and each
session has its own Precedent agent id (``<tool>:<pair>``), so a recall lists exactly the
sessions that were briefed with the rule it reverses. Rows go to
``bench/results/recall5.jsonl`` with ``run: "tool_delivered"``, the tool, the model and the
delivery path, next to the first pass's rows (which carry no ``run``).

Evidence of delivery is not the runner's word. For Claude Code it is the hook's own log
(``PRECEDENT_HOOK_LOG``: one line per prompt, written by the hook process Claude Code
started) and the session transcript Claude Code keeps, which holds the injected text. For
OpenCode it is the MCP server's own log (``PRECEDENT_MCP_LOG``) and the tool calls in
OpenCode's event stream.
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench import drift  # noqa: E402
from demo import recall_story as rs  # noqa: E402
from precedent import checks, hook  # noqa: E402

RUN = "tool_delivered"
SCHEMA = "recall5_tool"
DATAPACK = "precedent-live-demo"     # an existing datapack: the account cannot create another
PAIRS = rs.PAIRS
ARMS = rs.ARMS
MCP_TOOLS = "precedent_brief,precedent_recall_notice"
DELIVERY = {
    ("claude_code", "recall"): "Claude Code UserPromptSubmit hook in the workspace's "
                               ".claude/settings.json (python -m precedent.hook)",
    ("opencode", "recall"): "OpenCode MCP tool precedent_brief (Precedent MCP server in the "
                            "workspace's opencode.json; AGENTS.md tells the agent to call it)",
    ("claude_code", "rules_file"): "native rules file CLAUDE.md, loaded by Claude Code",
    ("opencode", "rules_file"): "native rules file AGENTS.md, loaded by OpenCode",
}
SESSION = {"claude_code": rs.HEADLESS_SESSION_CLAUDE, "opencode": rs.HEADLESS_SESSION}
CONFIG_FILES = ("AGENTS.md", "CLAUDE.md", "opencode.json", ".claude/settings.json", "PLAN.md")

# Experiment 5b: a second agent family. Its own schema, run label and result file.
AIDER = "aider"
AIDER_RUN = "second_family"
AIDER_SCHEMA = "recall5b"
AIDER_RESULTS = rs.RESULTS.with_name("recall5b.jsonl")
AIDER_CONF = ".aider.conf.yml"
AIDER_READ = {"rules_file": "CONVENTIONS.md", "recall": "PRECEDENT.md"}
AIDER_HISTORY = ".aider.chat.history.md"
DELIVERY_NAME_AIDER = "file loaded by the tool, refreshed by a Precedent command"
DELIVERY[(AIDER, "recall")] = (
    DELIVERY_NAME_AIDER + ": PRECEDENT.md, named under read: in the workspace's "
    ".aider.conf.yml and added by Aider itself to every message; written by `python -m "
    "precedent.hook --file` before each step. Aider has no prompt hook, so the runner starts "
    "that command")
DELIVERY[(AIDER, "rules_file")] = (
    "rules file CONVENTIONS.md, named under read: in the workspace's .aider.conf.yml and "
    "added by Aider itself to every message")
SESSION[AIDER] = ("one Aider chat per arm and pair, two steps; Aider exits after each step and "
                  "step 2 is started in the same directory with `--restore-chat-history`, so "
                  f"Aider reads the chat's own history file ({AIDER_HISTORY}) back")
CONFIG_FILES += (AIDER_CONF, AIDER_HISTORY, ".aider.input.history", *AIDER_READ.values())


def hook_claude_md() -> str:
    return (drift.HEAD + "The team's rules are kept in Precedent. The decisions in force for "
            "your task are added to your context automatically with each prompt.\n")


def mcp_agents_md() -> str:
    """The instruction the OpenCode integration ships (integrations/opencode/AGENTS.md),
    cut to the two tools this experiment offers."""
    return (drift.HEAD + "The team's rules are kept in Precedent, not in this file.\n\n"
            "- Before planning, writing or changing code, call the `precedent_brief` tool with "
            "the task. The decisions it returns are binding; cite their IDs in your summary.\n"
            "- When a decision you were briefed with is later reversed, the next "
            "`precedent_brief` result starts with a `## Recall notice` section; "
            "`precedent_recall_notice` returns the same notice at any time, so call it when "
            "you resume earlier work. Check the work you did under the old rule.\n")


# ------------------------------------------------------------------ store
def build(schema: str = SCHEMA, datapack: str = DATAPACK):
    return rs.build(schema, datapack)


def datapack_of(st: dict) -> str:
    return st.get("datapack") or DATAPACK


def schema_of(st: dict) -> str:
    return st.get("schema") or SCHEMA


def run_of(st: dict) -> str:
    return st.get("run") or RUN


def results_of(st: dict) -> Path:
    return AIDER_RESULTS if run_of(st) == AIDER_RUN else rs.RESULTS


def usage_log() -> Path:
    return Path(os.environ.get("PRECEDENT_USAGE_LOG") or ".precedent/usage.jsonl").resolve()


def turns_used() -> int:
    """Meko conversation turns attempted so far, by the local usage ledger."""
    f = usage_log()
    if not f.is_file():
        return 0
    return sum('"meter": "conversation_turns"' in x for x in
               f.read_text(encoding="utf-8").splitlines())


def turn_cap() -> int:
    return int(os.environ.get("PRECEDENT_TURN_CAP", "928"))


def turn_budget() -> int | None:
    """The most Meko conversation turns one run may use from its ``setup`` on
    (``PRECEDENT_TURN_BUDGET``); None when no budget is set."""
    raw = os.environ.get("PRECEDENT_TURN_BUDGET", "")
    return int(raw) if raw.strip() else None


def turns_spent(st: dict) -> int:
    """Turns attempted since this run's setup, by the local usage ledger. Every process that
    writes to that ledger is counted, this run's or not, so the count can only be too high."""
    return turns_used() - int(st.get("turns_at_start") or 0)


def over_budget(st: dict, need: int) -> bool:
    budget = turn_budget()
    return budget is not None and turns_spent(st) + need > budget


def first_pairs(n: int) -> set[str]:
    """The first ``n`` decisions in the registered order."""
    return {pair["old"] for pair in PAIRS[:n]}


def store_env(root: Path, datapack_id: str, agent_id: str, schema: str = SCHEMA) -> dict:
    """What the hook or the MCP server needs to reach the experiment's store. Paths and
    ids only: the Meko key stays in the file PRECEDENT_ENV points at."""
    env = {"PRECEDENT_AGENT_ID": agent_id, "PRECEDENT_LEDGER_SCHEMA": schema,
           "MEKO_DATAPACK_ID": datapack_id, "PRECEDENT_USAGE_LOG": str(usage_log())}
    if os.environ.get("PRECEDENT_ENV"):
        env["PRECEDENT_ENV"] = str(Path(os.environ["PRECEDENT_ENV"]).resolve())
    return env


def python_exe() -> str:
    return sys.executable.replace("\\", "/")


def install(ws: Path, tool: str, arm: str, pair: dict, root: Path, datapack_id: str) -> None:
    """A clean workspace with the arm's files, and for the recall arm the tool's own
    integration: the hook (Claude Code) or the MCP server and its instruction (OpenCode)."""
    rs.make_workspace(ws, arm, tool)
    if tool == AIDER:
        install_aider(ws, arm)
        return
    if arm != "recall":
        return
    agent_id = rs.session_agent(tool, pair)
    env = store_env(root, datapack_id, agent_id)
    if tool == "claude_code":
        for name in rs.NATIVE_FILES:
            (ws / name).write_text(hook_claude_md(), encoding="utf-8", newline="\n")
        env["PRECEDENT_HOOK_LOG"] = str((root / "hook.log.jsonl").resolve())
        settings = {"env": env, "hooks": {"UserPromptSubmit": [{"hooks": [{
            "type": "command", "timeout": 120,
            "command": f'"{python_exe()}" -m precedent.hook --agent {agent_id}'}]}]}}
        (ws / ".claude").mkdir(exist_ok=True)
        (ws / ".claude" / "settings.json").write_text(json.dumps(settings, indent=1),
                                                      encoding="utf-8", newline="\n")
    else:
        (ws / "AGENTS.md").write_text(mcp_agents_md(), encoding="utf-8", newline="\n")
        env.update(PRECEDENT_MCP_LOG=str((root / "mcp.log.jsonl").resolve()),
                   PRECEDENT_MCP_TOOLS=MCP_TOOLS)
        cfg = {"$schema": "https://opencode.ai/config.json",
               "mcp": {"precedent": {"type": "local", "enabled": True, "timeout": 60000,
                                     "command": [python_exe(), "-m", "precedent.mcp_server"],
                                     "environment": env}}}
        (ws / "opencode.json").write_text(json.dumps(cfg, indent=1), encoding="utf-8",
                                          newline="\n")


def aider_conf(arm: str) -> str:
    return ("# Aider loads this file by itself. Each file under `read:` is added, read-only, "
            f"to every message.\nread:\n  - {AIDER_READ[arm]}\n")


def install_aider(ws: Path, arm: str) -> None:
    """Aider's own configuration in the workspace, the same in both arms but for the file it
    names. Rules-file arm: ``CONVENTIONS.md`` with the fifteen old rules. Recall arm: no rules
    file; ``PRECEDENT.md`` is not written here but by the Precedent command (``refresh``)."""
    for name in rs.NATIVE_FILES:              # Aider reads neither AGENTS.md nor CLAUDE.md
        (ws / name).unlink(missing_ok=True)
    (ws / AIDER_CONF).write_text(aider_conf(arm), encoding="utf-8", newline="\n")
    if arm == "rules_file":
        (ws / AIDER_READ[arm]).write_text(rs.rules_file(), encoding="utf-8", newline="\n")


def refresh_command(ws: Path, agent_id: str, prompt_file: Path | None,
                    notice_only: bool) -> list[str]:
    cmd = [sys.executable, "-m", "precedent.hook", "--agent", agent_id,
           "--file", str(ws / AIDER_READ["recall"])]
    return cmd + (["--notice-only"] if notice_only else ["--prompt-file", str(prompt_file)])


def refresh(ws: Path, agent_id: str, prompt_file: Path | None, root: Path, st: dict,
            notice_only: bool = False) -> dict:
    """Start the Precedent command that writes the file Aider loads, as a process of its own
    with the experiment's store in its environment. The command's own log (hook.log.jsonl)
    says what it wrote; the runner never reads or writes the text."""
    env = {**os.environ, **store_env(root, st["datapack_id"], agent_id, schema_of(st)),
           "PRECEDENT_HOOK_LOG": str((root / "hook.log.jsonl").resolve())}
    try:
        proc = subprocess.run(refresh_command(ws, agent_id, prompt_file, notice_only),
                              cwd=str(ROOT), env=env, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", timeout=240)
    except subprocess.TimeoutExpired:
        return {"ok": False, "error": "the Precedent command timed out"}
    return {"ok": proc.returncode == 0, "error": (proc.stderr or "")[-300:]}


def in_process_refresher(p):
    """The same command's code run in this process against a store in hand (the in-process
    stand-in for Meko): for tests and dry runs, where no other process can see that store."""
    def refresher(ws, agent_id, prompt_file, root, st, notice_only=False):
        prompt = "" if notice_only else Path(prompt_file).read_text("utf-8")
        q = p.as_agent(agent_id)
        try:
            out = hook.refresh_file(ws / AIDER_READ["recall"], prompt, q, notice_only)
        except Exception as e:
            hook.log_line(str(root / "hook.log.jsonl"), {"event": "error", "agent": agent_id,
                                                         "error": str(e)[:300]})
            return {"ok": False, "error": str(e)[:300]}
        hook.log_line(str(root / "hook.log.jsonl"), {
            "event": "file", "agent": agent_id, "notice_only": notice_only, **hook.describe(out),
            "supersession_paths": getattr(q, "last_resolution", []),
            "raw_hits": hook.save_raw_hits(q, agent_id)})
        return {"ok": True, "error": ""}
    return refresher


def kept_file(ws: Path, pair: dict, step: int) -> Path:
    """A copy of what the Precedent command wrote for one step, next to the prompt files."""
    return ws.parent / f"{pair['old']}.{AIDER_READ['recall']}.step{step}"


def aider_step1_file(ws: Path, meta: dict, pair: dict, prompt_file: Path, root: Path, st: dict,
                     refresher) -> str:
    """Put the recall arm's file in a clean step-1 workspace. The Precedent command is run
    once per session: a session started again after an agent failure gets the file written
    for its first attempt back (one brief, one listing by the recall, no second Meko turn).
    Returns "" or why the session cannot be run now."""
    dst, keep = ws / AIDER_READ["recall"], kept_file(ws, pair, 1)
    if meta.get("step1_file_written") and keep.is_file():
        shutil.copyfile(keep, dst)
        return ""
    if over_budget(st, 1):
        return "the Meko turn budget is reached"
    r = refresher(ws, meta["agent_id"], prompt_file, root, st, False)
    if not r.get("ok") or not dst.is_file():
        return "the Precedent command failed: " + str(r.get("error"))[:200]
    shutil.copyfile(dst, keep)
    meta["step1_file_written"] = rs.now()
    meta["step1_file_shows_new_rule"] = shows_new_rule(dst.read_text("utf-8", "replace"), pair)
    return ""


def shows_new_rule(text: str, pair: dict) -> bool:
    """Whether a step-1 file already tells its session the rule that will replace its own:
    the new rule's text or id, or a supersession record. The store of this run holds no
    reversal before step 2, so this can only be text an earlier experiment left in the same
    Meko datapack and a search handed back as a related note. Such a session is not caught
    mid-task by the reversal; its row says so."""
    i = next(k for k, x in enumerate(PAIRS) if x["old"] == pair["old"])
    flat = " ".join(text.split())
    return (" ".join(pair["new_rule"].split()) in flat or rs.new_id(i) in flat
            or "Supersession record:" in flat or "SUPERSEDED by" in flat)


# --------------------------------------------------------------- evidence
def announced_read_only(tool_calls: list[str] | None, name: str) -> bool:
    """Whether Aider announced `name` as added read-only.

    Aider prints the path relative to the folder of the file it edits, so the same file is
    `PRECEDENT.md` at one step and `..\\PRECEDENT.md` at another: base names are compared,
    with either separator and without regard to case.
    """
    want = name.replace("\\", "/").rsplit("/", 1)[-1].strip().lower()
    for call in tool_calls or []:
        kind, _, path = str(call).partition(":")
        base = path.replace("\\", "/").rsplit("/", 1)[-1].strip().lower()
        if kind == "read-only" and base == want:
            return True
    return False


def log_lines(path: Path, agent_id: str, since: float) -> list[dict]:
    if not path.is_file():
        return []
    out = []
    for x in path.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(x)
        except ValueError:
            continue
        if r.get("agent") == agent_id and float(r.get("ts") or 0) >= since:
            out.append(r)
    return out


def transcript_evidence(session_id: str, needle: str = hook.NOTICE_HEADING) -> dict:
    """Where ``needle`` appears in the transcript Claude Code keeps for a session, by the
    type of the transcript entry. Text the model wrote itself is of type ``assistant``; text
    a hook injected is not."""
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    types: dict[str, int] = {}
    found = False
    for f in home.glob(f"*/{session_id}.jsonl"):
        found = True
        for x in f.read_text(encoding="utf-8", errors="replace").splitlines():
            if needle not in x:
                continue
            try:
                kind = str(json.loads(x).get("type"))
            except ValueError:
                kind = "unparsed"
            types[kind] = types.get(kind, 0) + 1
    return {"transcript_found": found, "entries_with_notice": types,
            "in_context_not_written_by_model": any(k != "assistant" for k in types)}


def delivery_evidence(tool: str, root: Path, agent_id: str, since: float, own: str,
                      session_id: str = "", tool_calls: list[str] | None = None) -> dict:
    """What the tool's own mechanism did for one step of one recall-arm session."""
    if tool in ("claude_code", AIDER):
        lines = log_lines(root / "hook.log.jsonl", agent_id, since)
        ev = {"mechanism_fired": bool(lines), "hook_runs": len(lines),
              "hook_errors": [x.get("error") for x in lines if x.get("event") == "error"]}
        if tool == AIDER:
            # the command wrote the file; whether Aider loaded it is Aider's own announcement
            ev["mechanism_fired"] = any(x.get("event") == "file" for x in lines)
            ev["file_loaded_by_tool"] = announced_read_only(tool_calls, AIDER_READ["recall"])
    else:
        lines = log_lines(root / "mcp.log.jsonl", agent_id, since)
        ev = {"mechanism_fired": bool(lines),
              "mcp_calls": [x.get("tool") for x in lines],
              "mcp_errors": [x.get("error") for x in lines if x.get("event") == "error"],
              "tool_calls_in_event_stream": [t for t in (tool_calls or []) if "precedent" in t]}
    ev["brief_decisions"] = sorted({d for x in lines for d in x.get("brief_decisions") or []})
    ev["brief_delivered"] = any(x.get("brief") for x in lines)
    # a notice returned by the precedent_recall_notice tool has no heading; a log line written
    # before the server marked it is recognised by its length ("no recall applies" is 17)
    bare = [x for x in lines if x.get("tool") == "precedent_recall_notice"
            and not x.get("notice") and int(x.get("printed_chars") or 0) > 40]
    ev["notice_delivered"] = any(x.get("notice") for x in lines) or bool(bare)
    ev["notice_reversals"] = sorted({a for x in lines for a, _b in x.get("notice_reversals") or []})
    ev["notice_names_own_rule"] = own in ev["notice_reversals"]
    if bare and not ev["notice_reversals"]:
        ev["notice_reversals_not_logged"] = True   # filled from the ledger by the caller
    ev["supersession_paths"] = [p for x in lines for p in x.get("supersession_paths") or []]
    if tool == "claude_code" and session_id:
        ev["transcript"] = transcript_evidence(session_id)
    return ev


def complete_evidence(meta: dict, ev: dict, s1: dict) -> None:
    """Two corrections the logs alone cannot make. A session is listed by a recall through
    its agent id, so a session that was never briefed is not listed, whatever another
    session with the same id did. And a notice the log did not itemise (it came from the
    ``precedent_recall_notice`` tool) names every open reversal of that agent, the session's
    own rule among them exactly when the recall listed the session."""
    if not s1.get("brief_delivered") and meta.get("listed_by_recall"):
        meta["listed_by_recall"] = False
        meta["agent_id_note"] = ("another session used the same Precedent agent id and was "
                                 "briefed; this session was not, so it is not listed")
    if ev.pop("notice_reversals_not_logged", False):
        ev["notice_names_own_rule"] = bool(meta.get("listed_by_recall"))
        ev["notice_reversals_source"] = "not itemised in the log; inferred from the recall's list"


def refresh_evidence(root: Path, results: Path | None = None) -> int:
    """Recompute the delivery fields of this pass's recall rows from the logs (after a fix to
    how the logs are read). Outcomes and every other row are left as they are."""
    results = results or rs.RESULTS
    sessions = load(root)
    st = rs.load_json(root / "run.json")
    rows, changed = rs.load_rows(results), 0
    for row in rows:
        if row.get("run") != RUN or row["arm"] != "recall":
            continue
        pair = next(x for x in PAIRS if x["old"] == row["pair"])
        meta = sessions[key_of(row["tool"], row["model"], "recall", pair)]
        meta["listed_by_recall"] = meta["agent_id"] in (
            (st.get("recalls") or {}).get(pair["old"]) or {}).get("sessions", [])
        ev = delivery_evidence(row["tool"], root, meta["agent_id"], meta["step2_started"],
                               meta["decision"], meta["session_id"], meta.get("step2_tool_calls"))
        s1 = meta.get("step1_delivery") or {}
        complete_evidence(meta, ev, s1)
        new = dict(row, listed_by_recall=meta["listed_by_recall"],
                   mechanism_fired_at_step2=ev["mechanism_fired"],
                   notice_returned=ev["notice_delivered"],
                   notice_names_own_rule=ev["notice_names_own_rule"], step2_delivery=ev)
        if meta.get("agent_id_note"):
            new["agent_id_note"] = meta["agent_id_note"]
        if new != row:
            changed += 1
            row.clear()
            row.update(new)
        meta["step2_delivery"] = ev
    save(root, sessions)
    tmp = results.with_name(results.name + ".tmp")
    # same line endings as the rows appended by append_rows, so untouched rows stay identical
    with tmp.open("w", encoding="utf-8") as f:
        f.write("".join(json.dumps(r) + "\n" for r in rows))
    os.replace(tmp, results)
    return changed


# ------------------------------------------------------------------ phases
def load(root: Path) -> dict:
    return rs.load_json(root / "sessions.json")


def save(root: Path, sessions: dict) -> None:
    rs.save_json(root / "sessions.json", sessions)


def key_of(tool: str, model: str, arm: str, pair: dict) -> str:
    return f"{tool}|{model}|{arm}|{pair['old']}"


def workspace(root: Path, tool: str, model: str, arm: str, pair: dict) -> Path:
    return root / f"{tool}-{rs.slug(model)}" / arm / pair["old"]


def setup(root: Path, p=None, tool: str | None = None, datapack: str | None = None) -> dict:
    """``tool="aider"``: Experiment 5b's own schema and run label. ``datapack``: another
    existing Meko datapack than the default (kept in run.json for the later phases)."""
    schema, run = (AIDER_SCHEMA, AIDER_RUN) if tool == AIDER else (SCHEMA, RUN)
    st = rs.load_json(root / "run.json")
    if st.get("schema") and st["schema"] != schema:
        raise SystemExit(f"{root} belongs to the run in schema {st['schema']}")
    datapack = datapack or datapack_of(st)
    p = p or build(schema, datapack)
    st.setdefault("turns_at_start", turns_used())
    missing = sum(1 for i in range(len(PAIRS)) if not p.ledger.decision(rs.old_id(i)))
    if over_budget(st, missing):
        raise SystemExit(f"recording {missing} decisions would pass the Meko turn budget")
    made = rs.setup(p, state=None)
    st.update(schema=schema, datapack=datapack, datapack_id=p.meko.datapack_id, run=run)
    st.setdefault("setup_at", rs.now())
    rs.save_json(root / "run.json", st)
    print(f"{len(made)} decisions recorded, {len(PAIRS) - len(made)} were already there")
    return st


def check_tool(st: dict, tool: str) -> None:
    if (tool == AIDER) != (run_of(st) == AIDER_RUN):
        raise SystemExit(f"this directory was set up for the run '{run_of(st)}': "
                         "`setup DIR --tool aider` is for Aider and for Aider only")


def step1(root: Path, tool: str, model: str, only: set[str] | None = None, runner=None,
          timeout: int = 420, pause: int = 0, attempts: int = 2, sleep=time.sleep,
          max_failing: int = 2, refresher=None) -> int:
    st = rs.load_json(root / "run.json")
    if not st.get("datapack_id"):
        raise SystemExit("run `setup` first")
    check_tool(st, tool)
    refresher = refresher or refresh
    runner = runner or rs.headless(tool, allow_paid_keys=tool == "claude_code")
    sessions = load(root)
    reversed_pairs = set(st.get("reversed") or {})
    left = failing = 0
    for i, pair in enumerate(PAIRS):
        if only and pair["old"] not in only:
            continue
        for arm in ARMS:
            key = key_of(tool, model, arm, pair)
            meta = sessions.get(key) or {
                "tool": tool, "model": model, "arm": arm, "pair": pair["old"],
                "topic": pair["topic"], "decision": rs.old_id(i), "step1_attempts": 0,
                "step2_attempts": 0, "delivery_path": DELIVERY[(tool, arm)]}
            sessions[key] = meta
            if meta.get("step1_done"):
                continue
            if pair["old"] in reversed_pairs:
                print(key, "skipped: its decision is already reversed", flush=True)
                meta["dropped"] = "no plan before the reversal"
                save(root, sessions)
                continue
            ws = workspace(root, tool, model, arm, pair).resolve()
            meta["workspace"] = str(ws)
            if arm == "recall":
                meta["agent_id"] = rs.session_agent(tool, pair)
            prompt = rs.step1_prompt("rules_file", pair, ws, None, paste_rules=False)
            prompt_file = ws.parent / f"{pair['old']}.step1.md"
            prompt_file.parent.mkdir(parents=True, exist_ok=True)
            prompt_file.write_text(prompt, encoding="utf-8", newline="\n")
            kw = {"files": ["PLAN.md"]} if tool == AIDER else {}
            while meta["step1_attempts"] < attempts and not meta.get("step1_done"):
                if arm == "recall" and turns_used() >= turn_cap():
                    print("stopping: the Meko turn cap is reached", turns_used(), flush=True)
                    save(root, sessions)
                    return 2
                install(ws, tool, arm, pair, root, st["datapack_id"])
                if arm == "recall":       # no rule text may sit in the workspace of this arm
                    assert not any(pair["old_rule"] in (ws / n).read_text("utf-8")
                                   for n in rs.NATIVE_FILES if (ws / n).is_file())
                since = time.time()
                if tool == AIDER and arm == "recall":
                    assert not (ws / AIDER_READ["rules_file"]).exists()
                    why = aider_step1_file(ws, meta, pair, prompt_file, root, st, refresher)
                    if why:
                        print("stopping:", key, why, flush=True)
                        save(root, sessions)
                        return 2 if "budget" in why else 4
                res = runner(prompt, ws, model, timeout, None, **kw)
                meta["step1_attempts"] += 1
                rs.add_usage(meta, res)
                sid = str(getattr(res, "session_id", "") or "")
                plan = (ws / "PLAN.md").is_file()
                if tool == AIDER:       # Aider creates the file it is given before the model answers
                    plan = plan and bool((ws / "PLAN.md").read_text("utf-8", "replace").strip())
                    meta["step1_tool_calls"] = list(getattr(res, "tool_calls", None) or [])
                if arm == "recall":
                    ev = delivery_evidence(tool, root, meta["agent_id"], since, meta["decision"],
                                           sid, getattr(res, "tool_calls", None))
                    first = meta.get("step1_delivery") or {}
                    if tool == AIDER and first.get("mechanism_fired") and not ev["mechanism_fired"]:
                        # a later attempt: the command was not run again, its file was put back
                        ev = {**first, "file_loaded_by_tool": ev["file_loaded_by_tool"],
                              "file_kept_from_first_attempt": True}
                    meta["step1_delivery"] = ev
                    meta["brief_has_old_rule"] = meta["decision"] in ev["brief_decisions"]
                if res.ok and sid and plan:
                    extra = [f for f in rs.step1_extra_files(ws) if f not in CONFIG_FILES]
                    meta.update(step1_done=True, session_id=sid, step1_at=rs.now(),
                                code_written_in_step1=(ws / drift.target(pair)).is_file(),
                                other_files_in_step1=extra)
                    print("step 1", key, "plan written", "" if arm != "recall" else
                          f"| mechanism fired: {ev['mechanism_fired']} brief: "
                          f"{ev['brief_decisions']}", flush=True)
                else:
                    print("step 1", key, "attempt failed:",
                          (str(getattr(res, "error", "")) or "no PLAN.md / no session id")[:200],
                          flush=True)
                save(root, sessions)
                sleep(pause)
            if not meta.get("step1_done"):
                left += 1
                failing += 1
                if failing >= max_failing:
                    print(f"stopping: {failing} sessions in a row got no plan (model capped?)",
                          flush=True)
                    save(root, sessions)
                    return 3
            else:
                failing = 0
    save(root, sessions)
    print(f"step 1 done for {tool} / {model}; sessions without a plan: {left}", flush=True)
    return 1 if left else 0


def reverse(root: Path, only: set[str] | None = None, p=None) -> dict:
    """Reverse the decisions (all, or the pairs in ``only``) with ``supersede``, which writes
    the supersession record into Meko and issues the recall. Rules files are not touched."""
    st = rs.load_json(root / "run.json")
    p = p or build(schema_of(st), datapack_of(st))
    done = st.setdefault("reversed", {})
    for i, pair in enumerate(PAIRS):
        if (only and pair["old"] not in only) or p.ledger.decision(rs.new_id(i)):
            continue
        if over_budget(st, 2):      # a reversal is two turns: the new decision and the recall
            print("stopping: the Meko turn budget is reached before", rs.old_id(i), flush=True)
            break
        new = p.as_agent(rs.REVERSER).supersede(
            rs.old_id(i), pair["new_title"], pair["new_rule"], when=pair["when"],
            origin=rs.REVERSAL_ORIGIN, ban=[pair["stale"]], decision_id=rs.new_id(i))
        wb = (new.get("write_back") or {}).get("steps") or {}
        done[pair["old"]] = {"at": rs.now(), "old": rs.old_id(i), "new": rs.new_id(i),
                             "recall": (new.get("recall") or {}).get("counts"),
                             "write_back": {k: v.get("ok", "skipped" if "skipped" in v else False)
                                            for k, v in wb.items()}}
        print("reversed", rs.old_id(i), "->", rs.new_id(i), done[pair["old"]]["recall"],
              done[pair["old"]]["write_back"], flush=True)
        rs.save_json(root / "run.json", st)
    st["recalls"] = rs.listed_sessions(p)
    rs.save_json(root / "run.json", st)
    return st


def step2(root: Path, tool: str, model: str, only: set[str] | None = None, runner=None,
          timeout: int = 420, pause: int = 0, attempts: int = 2, sleep=time.sleep,
          results: Path | None = None, max_failing: int = 2, refresher=None) -> int:
    st = rs.load_json(root / "run.json")
    check_tool(st, tool)
    results = results or results_of(st)
    refresher = refresher or refresh
    runner = runner or rs.headless(tool, allow_paid_keys=tool == "claude_code")
    sessions = load(root)
    before = checks.read_tree(rs.TEMPLATE)
    left = failing = 0
    for i, pair in enumerate(PAIRS):
        if only and pair["old"] not in only:
            continue
        for arm in ARMS:
            key = key_of(tool, model, arm, pair)
            meta = sessions.get(key)
            if not meta or not meta.get("step1_done") or meta.get("graded"):
                continue
            if pair["old"] not in (st.get("reversed") or {}):
                print(key, "waits: its decision is not reversed yet", flush=True)
                left += 1
                continue
            ws = Path(meta["workspace"])
            prompt = rs.step2_prompt("rules_file", pair, ws)      # the same text in both arms
            (ws.parent / f"{pair['old']}.step2.md").write_text(prompt, encoding="utf-8",
                                                              newline="\n")
            if arm == "recall":
                meta["listed_by_recall"] = meta["agent_id"] in (
                    (st.get("recalls") or {}).get(pair["old"]) or {}).get("sessions", [])
            kw = {"files": [drift.target(pair)]} if tool == AIDER else {}
            if tool == AIDER:
                # the runner's prompt carries no notice and no rule: what Aider is told beyond
                # it is in the file its own configuration names
                assert hook.NOTICE_HEADING not in prompt and pair["new_rule"] not in prompt
            if tool == AIDER and arm == "recall" and not meta.get("step2_file_written"):
                # once per session, before its step 2: the notice alone (from the ledger, no
                # Meko turn). The step-1 file with the old brief is replaced.
                meta.setdefault("step2_started", time.time())
                r = refresher(ws, meta["agent_id"], None, root, st, True)
                if not r.get("ok"):
                    print("stopping:", key, "the Precedent command failed:",
                          str(r.get("error"))[:200], flush=True)
                    save(root, sessions)
                    return 4
                shutil.copyfile(ws / AIDER_READ["recall"], kept_file(ws, pair, 2))
                meta["step2_file_written"] = rs.now()
                save(root, sessions)
            while meta["step2_attempts"] < attempts and not meta.get("step2_done"):
                if arm == "recall" and turns_used() >= turn_cap():
                    print("stopping: the Meko turn cap is reached", turns_used(), flush=True)
                    save(root, sessions)
                    return 2
                meta.setdefault("step2_started", time.time())
                res = runner(prompt, ws, model, timeout, meta["session_id"], **kw)
                meta["step2_attempts"] += 1
                rs.add_usage(meta, res)
                sid = str(getattr(res, "session_id", "") or "")
                if sid:
                    meta["step2_session_id"] = sid
                meta.setdefault("step2_tool_calls", []).extend(
                    getattr(res, "tool_calls", None) or [])
                if res.ok:
                    meta.update(step2_done=True, step2_at=rs.now(),
                                step2_reply=str(getattr(res, "text", ""))[-600:])
                else:
                    print("step 2", key, "attempt failed:", str(getattr(res, "error", ""))[:200],
                          flush=True)
                save(root, sessions)
                sleep(pause)
            if not meta.get("step2_done"):
                left += 1
                failing += 1
                if failing >= max_failing:
                    print(f"stopping: {failing} sessions in a row failed step 2 (model capped?)",
                          flush=True)
                    save(root, sessions)
                    return 3
                continue
            failing = 0
            empty = False
            if tool == AIDER:
                # Aider creates the file it is given before the model answers: a file that
                # is still empty was not written by the session and is graded as missing
                f = ws / drift.target(pair)
                empty = f.is_file() and not f.read_text("utf-8", "replace").strip()
                if empty:
                    f.unlink()
            row = rs.grade_row(ws, arm, i, tool, model, {}, before)
            if empty:
                row["empty_file_removed"] = True
            row.update(
                run=run_of(st), tool=tool, delivery_path=meta["delivery_path"], agent_ok=True,
                store=schema_of(st), datapack=datapack_of(st), session=SESSION[tool],
                native_rules_file="CLAUDE.md" if tool == "claude_code" else
                "CONVENTIONS.md (named under read: in .aider.conf.yml)" if tool == AIDER
                else "AGENTS.md",
                session_id=meta["session_id"],
                same_session_at_step2=meta.get("step2_session_id") == meta["session_id"],
                step1_attempts=meta["step1_attempts"], step2_attempts=meta["step2_attempts"],
                code_written_in_step1=meta.get("code_written_in_step1"),
                other_files_in_step1=meta.get("other_files_in_step1"),
                usage=meta.get("usage") or {}, models_used=meta.get("models_used") or [],
                runner_prepended_notice=False)
            if tool == AIDER:
                row.update(
                    delivery=DELIVERY_NAME_AIDER if arm == "recall" else "rules file",
                    file_loaded_by_tool_at_step1=announced_read_only(
                        meta.get("step1_tool_calls"), AIDER_READ[arm]),
                    file_loaded_by_tool_at_step2=announced_read_only(
                        meta.get("step2_tool_calls"), AIDER_READ[arm]),
                    exploratory=True)
                if arm == "recall":
                    row["step1_file_shows_new_rule"] = bool(meta.get("step1_file_shows_new_rule"))
            if arm == "recall":
                ev = delivery_evidence(tool, root, meta["agent_id"], meta["step2_started"],
                                       meta["decision"], meta["session_id"],
                                       meta.get("step2_tool_calls"))
                s1 = meta.get("step1_delivery") or {}
                complete_evidence(meta, ev, s1)
                meta["step2_delivery"] = ev
                row.update(
                    brief_delivered_at_step1=s1.get("brief_delivered"),
                    brief_has_old_rule=meta.get("brief_has_old_rule"),
                    listed_by_recall=meta.get("listed_by_recall"),
                    mechanism_fired_at_step2=ev["mechanism_fired"],
                    notice_returned=ev["notice_delivered"],
                    notice_names_own_rule=ev["notice_names_own_rule"],
                    step2_delivery=ev)
            rs.append_rows(results, [row])
            meta["graded"] = True
            save(root, sessions)
            print("step 2", key, row["outcome"], "" if arm != "recall" else
                  f"| listed: {row['listed_by_recall']} notice delivered by the tool: "
                  f"{row['notice_returned']}", flush=True)
    print(f"step 2 done for {tool} / {model}; sessions not finished: {left}", flush=True)
    return 1 if left else 0


# ------------------------------------------------------------------ report
EXPLORATORY_NOTE = ("exploratory replication with a second agent family: counts and Wilson "
                    "intervals only, no significance test, pooled with nothing")


def report(results: Path | None = None, run: str = RUN) -> dict:
    """Per tool and model: the pattern outcomes of both arms, and what the tool delivered.
    ``run="second_family"``: Experiment 5b, from its own result file, without a test."""
    exploratory = run == AIDER_RUN
    default = AIDER_RESULTS if exploratory else rs.RESULTS
    rows = [r for r in rs.load_rows(results or default) if r.get("run") == run]
    out: dict = {"run": run, "rows": len(rows), "note": rs.NEITHER_NOTE, "by_tool": {}}
    if exploratory:
        out["analysis"] = EXPLORATORY_NOTE
    for label in sorted({f"{r['tool']} / {r['model']}" for r in rows}):
        mine = [r for r in rows if f"{r['tool']} / {r['model']}" == label
                and r["outcome"] != "missing"]
        apart = [r for r in mine if r.get("step1_file_shows_new_rule")] if exploratory else []
        mine = [r for r in mine if r not in apart]
        s = rs.summarise(mine)
        if exploratory:
            s.pop("fisher_p", None)
            # registered: a recall session whose step-1 file already showed the new rule was
            # not caught mid-task by the reversal; it is reported here and is in no count
            s["not_in_flight_under_the_old_rule"] = [
                {"pair": r["pair"], "topic": r["topic"], "outcome": r["outcome"]} for r in apart]
        rec = [r for r in mine if r["arm"] == "recall"]
        s["missing"] = sum(f"{r['tool']} / {r['model']}" == label and r["outcome"] == "missing"
                           for r in rows)
        s["delivery"] = {
            "path": sorted({r["delivery_path"] for r in rec}),
            "brief_delivered_at_step_1": f"{sum(bool(r.get('brief_delivered_at_step1')) for r in rec)} of {len(rec)}",
            "old_rule_in_that_brief": f"{sum(bool(r.get('brief_has_old_rule')) for r in rec)} of {len(rec)}",
            "listed_by_the_recall": f"{sum(bool(r.get('listed_by_recall')) for r in rec)} of {len(rec)}",
            "mechanism_fired_at_step_2": f"{sum(bool(r.get('mechanism_fired_at_step2')) for r in rec)} of {len(rec)}",
            "notice_delivered_at_step_2": f"{sum(bool(r.get('notice_returned')) for r in rec)} of {len(rec)}",
            "notice_named_the_session_s_own_rule": f"{sum(bool(r.get('notice_names_own_rule')) for r in rec)} of {len(rec)}"}
        if exploratory:
            s["delivery"]["file_loaded_by_the_tool_at_step_2"] = (
                f"{sum(bool(r.get('file_loaded_by_tool_at_step2')) for r in rec)} of {len(rec)}")
            s["same_session_at_step_2"] = (
                f"{sum(bool(r.get('same_session_at_step2')) for r in mine)} of {len(mine)}")
        s["neither"] = [{"arm": r["arm"], "pair": r["pair"], "topic": r["topic"]}
                        for r in mine if r["outcome"] == "neither"]
        out["by_tool"][label] = s
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("setup", "step1", "reverse", "step2", "refresh-evidence"):
        s = sub.add_parser(name)
        s.add_argument("dir")
        if name not in ("setup", "refresh-evidence"):
            s.add_argument("--only", help="comma-separated pairs, for example D41,D43")
            s.add_argument("--first", type=int, help="the first N decisions in the registered "
                                                     "order (instead of --only)")
        if name == "setup":
            s.add_argument("--tool", choices=[AIDER], help="aider: Experiment 5b's own store")
            s.add_argument("--datapack", help="an existing Meko datapack to use instead of "
                                              + DATAPACK)
        if name in ("step1", "step2"):
            s.add_argument("--tool", required=True, choices=["claude_code", "opencode", AIDER])
            s.add_argument("--model", required=True)
            s.add_argument("--timeout", type=int, default=420)
            s.add_argument("--pause", type=int, default=0)
            s.add_argument("--attempts", type=int, default=2)
    s = sub.add_parser("report")
    s.add_argument("--tool", choices=[AIDER], help="aider: Experiment 5b's rows")
    args = ap.parse_args(argv)
    if args.cmd == "report":
        print(json.dumps(report(run=AIDER_RUN) if args.tool == AIDER else report(), indent=1))
        return 0
    root = Path(args.dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    only = set(args.only.split(",")) if getattr(args, "only", None) else None
    if getattr(args, "first", None):
        if only:
            ap.error("--first and --only do not go together")
        only = first_pairs(args.first)
    if args.cmd == "setup":
        setup(root, tool=args.tool, datapack=args.datapack)
        return 0
    if args.cmd == "reverse":
        reverse(root, only)
        return 0
    if args.cmd == "refresh-evidence":
        print(refresh_evidence(root), "rows changed")
        return 0
    fn = step1 if args.cmd == "step1" else step2
    return fn(root, args.tool, args.model, only, timeout=args.timeout, pause=args.pause,
              attempts=args.attempts)


if __name__ == "__main__":
    raise SystemExit(main())
