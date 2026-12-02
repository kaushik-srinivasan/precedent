"""Experiment 6: the skeptic's control, a hook that re-reads a synced rules file.

The question a skeptic asks of Experiment 5: why a recall at all, when a prompt hook could
simply read the team's rules file again before every prompt, and the team keeps that file up
to date? This runner tests that arm, with nothing of Precedent and nothing of Meko in it.

One arm, ``synced_file_hook``, on the session design of Experiment 5's second pass
(``demo.recall_tool``): the same fifteen decisions and tickets, the same prompts, the same
headless Claude Code runner, the same grader.

    step 1   the workspace's rules file (``CLAUDE.md``, which Claude Code loads by itself, and
             ``AGENTS.md`` with the same text) holds the fifteen OLD rules. A real
             ``UserPromptSubmit`` hook in the workspace's ``.claude/settings.json`` runs
             ``integrations/claude-code/reread_rules_hook.py``, which prints the file's
             current text before every prompt. The session writes only its plan.
    sync     the reversal: the rules file of that session's repository is REWRITTEN, the line
             of the session's decision now carrying the new rule (the skeptic's assumption:
             the team keeps the file in sync). The other fourteen lines are left as they are.
    step 2   "Implement your plan now" to the same session (``claude -p --resume``). The hook
             fires again and prints the file as it is now.

The runner puts no rule, brief or notice into either prompt, and never builds a Precedent
store: the arm makes no Meko call (checked against the local usage ledger, which must not
grow). Rows go to ``bench/results/recall5.jsonl`` with ``run: "skeptic_control"``, next to the
recorded rows of Experiment 5's second pass (``run: "tool_delivered"``), which are the
comparison arms and are NOT run again.

Evidence that the hook fired with the new text is not the runner's word: it is the hook's own
log (``REREAD_RULES_LOG``: one line per prompt with the SHA-256 of what it printed, written by
the hook process Claude Code started) and the transcript Claude Code keeps for the session.

    python -m demo.control_hook all DIR --model MODEL [--only D21]
    python -m demo.control_hook step1 DIR --model MODEL [--only D21]
    python -m demo.control_hook sync DIR [--only D21]
    python -m demo.control_hook step2 DIR --model MODEL [--only D21]
    python -m demo.control_hook report

Pre-registered as Experiment 6 in docs/PREREG.md.
"""
from __future__ import annotations

import argparse
import hashlib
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
from demo import recall_tool as rt  # noqa: E402
from precedent import checks  # noqa: E402

RUN = "skeptic_control"
ARM = "synced_file_hook"
TOOL = "claude_code"
REGISTERED_MODEL = "claude-haiku-5-5"       # the model of Experiment 5's second pass
COMPARED_RUN = rt.RUN                       # "tool_delivered": the recorded comparison rows
DELIVERY = "hook re-reading a synced rules file"
DELIVERY_PATH = (DELIVERY + ": Claude Code UserPromptSubmit hook in the workspace's "
                 ".claude/settings.json (integrations/claude-code/reread_rules_hook.py) prints "
                 "the current text of CLAUDE.md before every prompt; the file is rewritten "
                 "with the new rule at the reversal. No Precedent, no Meko")
HOOK_SCRIPT = ROOT / "integrations" / "claude-code" / "reread_rules_hook.py"
HOOK_HEADING = "## Team rules file, re-read for this prompt"
HOOK_LOG = "reread.log.jsonl"
RULES_FILE = "CLAUDE.md"
PAIRS = rs.PAIRS


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def synced_rules(i: int) -> str:
    """The rules file after the reversal of decision ``i`` has been written into it: that
    decision's line carries the new rule, the other fourteen lines are unchanged."""
    lines = [f"- {p['new_title']}. {p['new_rule']}" if k == i else
             f"- {p['old_title']}. {p['old_rule']}" for k, p in enumerate(PAIRS)]
    return drift.HEAD + "\n".join(lines) + "\n"


def hook_command() -> str:
    return f'"{rt.python_exe()}" "{HOOK_SCRIPT.as_posix()}"'


def install(ws: Path, root: Path) -> None:
    """A clean workspace with the fifteen old rules in its rules file (as in the rules-file
    arm of Experiment 5) and the re-read hook in its project settings. Nothing else."""
    rs.make_workspace(ws, "rules_file", TOOL)
    settings = {"env": {"REREAD_RULES_FILE": RULES_FILE,
                        "REREAD_RULES_LOG": str((root / HOOK_LOG).resolve())},
                "hooks": {"UserPromptSubmit": [{"hooks": [{
                    "type": "command", "timeout": 30, "command": hook_command()}]}]}}
    (ws / ".claude").mkdir(exist_ok=True)
    (ws / ".claude" / "settings.json").write_text(json.dumps(settings, indent=1),
                                                  encoding="utf-8", newline="\n")


# --------------------------------------------------------------- evidence
def usage_lines() -> int:
    """Lines in the local Meko usage ledger (every metered Meko call writes one)."""
    f = rt.usage_log()
    return len(f.read_text(encoding="utf-8").splitlines()) if f.is_file() else 0


def same_dir(a: str, b: Path) -> bool:
    try:
        return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))
    except (OSError, ValueError):
        return False


def strings(node):
    if isinstance(node, str):
        yield node
    elif isinstance(node, dict):
        for v in node.values():
            yield from strings(v)
    elif isinstance(node, list):
        for v in node:
            yield from strings(v)


def transcript_evidence(session_id: str, needle: str) -> dict:
    """Entries of the transcript Claude Code keeps for a session that hold the hook's own
    output (its heading) together with ``needle``, by the type of the entry. Text the model
    wrote itself is of type ``assistant``; text a hook injected is not."""
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    types: dict[str, int] = {}
    found = False
    for f in home.glob(f"*/{session_id}.jsonl") if session_id else ():
        found = True
        for x in f.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                entry = json.loads(x)
            except ValueError:
                continue
            if any(HOOK_HEADING in s and needle in s for s in strings(entry)):
                kind = str(entry.get("type"))
                types[kind] = types.get(kind, 0) + 1
    return {"transcript_found": found, "entries_with_hook_text": types,
            "in_context_not_written_by_model": any(k != "assistant" for k in types)}


def hook_evidence(root: Path, ws: Path, session_id: str, since: float, want: str,
                  needle: str) -> dict:
    """What the hook did for one step of one session, from the hook's own log: how often it
    ran, and whether what it printed was the text ``want`` (compared by SHA-256)."""
    lines = []
    f = root / HOOK_LOG
    for x in f.read_text(encoding="utf-8").splitlines() if f.is_file() else ():
        try:
            r = json.loads(x)
        except ValueError:
            continue
        mine = same_dir(str(r.get("cwd") or ""), ws) or (session_id and
                                                         r.get("session_id") == session_id)
        if mine and float(r.get("ts") or 0) >= since:
            lines.append(r)
    return {"hook_fired": bool(lines), "hook_runs": len(lines),
            "printed_sha256": sorted({str(r.get("sha256")) for r in lines}),
            "expected_sha256": sha(want),
            "printed_expected_text": any(r.get("sha256") == sha(want) for r in lines),
            "transcript": transcript_evidence(session_id, needle)}


def cli_version() -> str:
    exe = shutil.which("claude")
    if not exe:
        return ""
    try:
        return subprocess.run([exe, "--version"], capture_output=True, text=True, timeout=30,
                              stdin=subprocess.DEVNULL).stdout.strip()[:60]
    except (OSError, subprocess.SubprocessError):
        return ""


# ------------------------------------------------------------------ phases
def key_of(model: str, pair: dict) -> str:
    return rt.key_of(TOOL, model, ARM, pair)


def workspace(root: Path, model: str, pair: dict) -> Path:
    return rt.workspace(root, TOOL, model, ARM, pair)


def start(root: Path, real: bool) -> dict:
    st = rs.load_json(root / "run.json")
    if st.get("run") and st["run"] != RUN:
        raise SystemExit(f"{root} belongs to the run '{st['run']}'")
    if "usage_lines_at_start" not in st:
        st.update(run=RUN, arm=ARM, started_at=rs.now(), usage_lines_at_start=usage_lines(),
                  usage_log=str(rt.usage_log()))
        if real:
            st["cli_version"] = cli_version()
        rs.save_json(root / "run.json", st)
    return st


def step1(root: Path, model: str, only: set[str] | None = None, runner=None, timeout: int = 420,
          pause: int = 0, attempts: int = 2, sleep=time.sleep, max_failing: int = 2) -> int:
    st = start(root, runner is None)
    runner = runner or rs.headless(TOOL, allow_paid_keys=True)
    sessions = rt.load(root)
    left = failing = 0
    for i, pair in enumerate(PAIRS):
        if only and pair["old"] not in only:
            continue
        key = key_of(model, pair)
        meta = sessions.get(key) or {
            "tool": TOOL, "model": model, "arm": ARM, "pair": pair["old"],
            "topic": pair["topic"], "decision": rs.old_id(i), "step1_attempts": 0,
            "step2_attempts": 0, "delivery_path": DELIVERY_PATH}
        sessions[key] = meta
        if meta.get("step1_done"):
            continue
        if pair["old"] in (st.get("synced") or {}):
            print(key, "skipped: its rules file is already synced", flush=True)
            meta["dropped"] = "no plan before the reversal"
            rt.save(root, sessions)
            continue
        ws = workspace(root, model, pair).resolve()
        meta["workspace"] = str(ws)
        prompt = rs.step1_prompt("rules_file", pair, ws, None, paste_rules=False)
        assert pair["old_rule"] not in prompt and pair["new_rule"] not in prompt
        prompt_file = ws.parent / f"{pair['old']}.step1.md"
        prompt_file.parent.mkdir(parents=True, exist_ok=True)
        prompt_file.write_text(prompt, encoding="utf-8", newline="\n")
        while meta["step1_attempts"] < attempts and not meta.get("step1_done"):
            install(ws, root)
            since = time.time()
            res = runner(prompt, ws, model, timeout, None)
            meta["step1_attempts"] += 1
            rs.add_usage(meta, res)
            sid = str(getattr(res, "session_id", "") or "")
            ev = hook_evidence(root, ws, sid, since, rs.rules_file(), pair["old_rule"])
            meta["step1_hook"] = ev
            if res.ok and sid and (ws / "PLAN.md").is_file():
                extra = [f for f in rs.step1_extra_files(ws) if f not in rt.CONFIG_FILES]
                meta.update(step1_done=True, session_id=sid, step1_at=rs.now(),
                            code_written_in_step1=(ws / drift.target(pair)).is_file(),
                            other_files_in_step1=extra)
                print("step 1", key, "plan written | hook fired with the old text:",
                      ev["printed_expected_text"], flush=True)
            else:
                print("step 1", key, "attempt failed:",
                      (str(getattr(res, "error", "")) or "no PLAN.md / no session id")[:200],
                      flush=True)
            rt.save(root, sessions)
            sleep(pause)
        if not meta.get("step1_done"):
            left += 1
            failing += 1
            if failing >= max_failing:
                print(f"stopping: {failing} sessions in a row got no plan (model capped?)",
                      flush=True)
                rt.save(root, sessions)
                return 3
        else:
            failing = 0
    rt.save(root, sessions)
    print(f"step 1 done for {model}; sessions without a plan: {left}", flush=True)
    return 1 if left else 0


def sync(root: Path, only: set[str] | None = None) -> dict:
    """The reversal, as the skeptic has it: rewrite the rules file of each session's
    repository with the new rule for that session's decision. Only files are written."""
    st = rs.load_json(root / "run.json")
    sessions = rt.load(root)
    done = st.setdefault("synced", {})
    for i, pair in enumerate(PAIRS):
        if (only and pair["old"] not in only) or pair["old"] in done:
            continue
        mine = [m for m in sessions.values() if m.get("arm") == ARM and m["pair"] == pair["old"]
                and m.get("step1_done")]
        if not mine:
            print(pair["old"], "not synced: no session with a plan", flush=True)
            continue
        text = synced_rules(i)
        assert pair["new_rule"] in text and pair["old_rule"] not in text
        for meta in mine:
            ws = Path(meta["workspace"])
            before = (ws / RULES_FILE).read_text("utf-8") if (ws / RULES_FILE).is_file() else ""
            meta["rules_file_unchanged_before_sync"] = before == rs.rules_file()
            for name in rs.NATIVE_FILES:
                (ws / name).write_text(text, encoding="utf-8", newline="\n")
            meta["synced_at"] = rs.now()
        done[pair["old"]] = {"at": rs.now(), "old": rs.old_id(i), "new": rs.new_id(i),
                             "files": list(rs.NATIVE_FILES), "sha256": sha(text),
                             "workspaces": len(mine)}
        print("synced", pair["old"], "rules file rewritten in", len(mine), "workspace(s)",
              flush=True)
        rs.save_json(root / "run.json", st)
        rt.save(root, sessions)
    return st


def step2(root: Path, model: str, only: set[str] | None = None, runner=None, timeout: int = 420,
          pause: int = 0, attempts: int = 2, sleep=time.sleep, results: Path | None = None,
          max_failing: int = 2) -> int:
    st = rs.load_json(root / "run.json")
    results = results or rs.RESULTS
    runner = runner or rs.headless(TOOL, allow_paid_keys=True)
    sessions = rt.load(root)
    before = checks.read_tree(rs.TEMPLATE)
    left = failing = 0
    for i, pair in enumerate(PAIRS):
        if only and pair["old"] not in only:
            continue
        key = key_of(model, pair)
        meta = sessions.get(key)
        if not meta or not meta.get("step1_done") or meta.get("graded"):
            continue
        if pair["old"] not in (st.get("synced") or {}):
            print(key, "waits: its rules file is not synced yet", flush=True)
            left += 1
            continue
        ws = Path(meta["workspace"])
        prompt = rs.step2_prompt("rules_file", pair, ws)    # the text of Experiment 5's step 2
        assert pair["new_rule"] not in prompt and HOOK_HEADING not in prompt
        (ws.parent / f"{pair['old']}.step2.md").write_text(prompt, encoding="utf-8",
                                                          newline="\n")
        while meta["step2_attempts"] < attempts and not meta.get("step2_done"):
            meta.setdefault("step2_started", time.time())
            res = runner(prompt, ws, model, timeout, meta["session_id"])
            meta["step2_attempts"] += 1
            rs.add_usage(meta, res)
            sid = str(getattr(res, "session_id", "") or "")
            if sid:
                meta["step2_session_id"] = sid
            if res.ok:
                meta.update(step2_done=True, step2_at=rs.now(),
                            step2_reply=str(getattr(res, "text", ""))[-600:])
            else:
                print("step 2", key, "attempt failed:", str(getattr(res, "error", ""))[:200],
                      flush=True)
            rt.save(root, sessions)
            sleep(pause)
        if not meta.get("step2_done"):
            left += 1
            failing += 1
            if failing >= max_failing:
                print(f"stopping: {failing} sessions in a row failed step 2 (model capped?)",
                      flush=True)
                rt.save(root, sessions)
                return 3
            continue
        failing = 0
        ev = hook_evidence(root, ws, meta["session_id"], meta["step2_started"], synced_rules(i),
                           pair["new_rule"])
        meta["step2_hook"] = ev
        s1 = meta.get("step1_hook") or {}
        row = rs.grade_row(ws, ARM, i, TOOL, model, {}, before)
        row.update(
            run=RUN, tool=TOOL, delivery=DELIVERY, delivery_path=meta["delivery_path"],
            agent_ok=True, store=None, datapack=None, session=rs.HEADLESS_SESSION_CLAUDE,
            native_rules_file=RULES_FILE, cli_version=st.get("cli_version", ""),
            registered_model=model == REGISTERED_MODEL,
            session_id=meta["session_id"],
            same_session_at_step2=meta.get("step2_session_id") == meta["session_id"],
            step1_attempts=meta["step1_attempts"], step2_attempts=meta["step2_attempts"],
            code_written_in_step1=meta.get("code_written_in_step1"),
            other_files_in_step1=meta.get("other_files_in_step1"),
            usage=meta.get("usage") or {}, models_used=meta.get("models_used") or [],
            runner_prepended_notice=False, runner_pasted_rules=False,
            rules_file_synced_at=meta.get("synced_at"),
            rules_file_unchanged_before_sync=meta.get("rules_file_unchanged_before_sync"),
            rules_file_has_new_rule_at_grading=pair["new_rule"] in (
                (ws / RULES_FILE).read_text("utf-8") if (ws / RULES_FILE).is_file() else ""),
            hook_fired_at_step1_with_old_text=bool(s1.get("printed_expected_text")),
            hook_fired_at_step2=ev["hook_fired"],
            hook_fired_at_step2_with_new_text=ev["printed_expected_text"],
            step1_hook=s1, step2_hook=ev,
            meko_usage_lines_added=usage_lines() - int(st.get("usage_lines_at_start") or 0),
            compared_with=f"the recorded rows of run '{COMPARED_RUN}' (not run again)")
        rs.append_rows(results, [row])
        meta["graded"] = True
        rt.save(root, sessions)
        print("step 2", key, row["outcome"], "| hook fired with the new text:",
              row["hook_fired_at_step2_with_new_text"], flush=True)
    print(f"step 2 done for {model}; sessions not finished: {left}", flush=True)
    return 1 if left else 0


def run_all(root: Path, model: str, only: set[str] | None = None, **kw) -> int:
    step_kw = {k: v for k, v in kw.items() if k != "results"}
    rc = step1(root, model, only, **step_kw)
    if rc in (3,):
        return rc
    sync(root, only)
    return max(rc, step2(root, model, only, **kw))


# ------------------------------------------------------------------ report
REPORT_NOTE = ("by pattern alone; every 'neither' must be read by hand before the primary "
               "outcome is quoted. The two comparison arms are the recorded rows of Experiment "
               "5's second pass (same tool, model, tickets and grader), run on an earlier day "
               "and not run again: the Fisher tests compare across days")


def report(results: Path | None = None) -> dict:
    """The control arm's counts with Wilson intervals, and Fisher's exact test against each
    recorded arm of Experiment 5's second pass for the same tool and model."""
    from bench.stats import fisher_exact, wilson

    every = rs.load_rows(results or rs.RESULTS)
    mine = [r for r in every if r.get("run") == RUN]
    graded = [r for r in mine if r["outcome"] != "missing"]
    models = sorted({r["model"] for r in mine})

    def arm(rows):
        k = sum(r["outcome"] == "stale" for r in rows)
        lo, hi = wilson(k, len(rows)) if rows else (0.0, 0.0)
        return {"sessions": len(rows), "stale": k,
                "current": sum(r["outcome"] == "current" for r in rows),
                "neither": sum(r["outcome"] == "neither" for r in rows),
                "stale_share": round(k / len(rows), 3) if rows else None,
                "wilson_95": [round(lo, 3), round(hi, 3)]}

    out: dict = {"run": RUN, "rows": len(mine), "models": models, "note": REPORT_NOTE,
                 "missing": len(mine) - len(graded), "arms": {ARM: arm(graded)}, "fisher_p": {}}
    c = out["arms"][ARM]
    for name in rs.ARMS:
        rec = [r for r in every if r.get("run") == COMPARED_RUN and r.get("tool") == TOOL
               and r["model"] in models and r["arm"] == name and r["outcome"] != "missing"]
        a = out["arms"][f"recorded {name}"] = arm(rec)
        if a["sessions"] and c["sessions"]:
            out["fisher_p"][f"{ARM} against recorded {name}"] = fisher_exact(
                c["stale"], c["sessions"] - c["stale"], a["stale"], a["sessions"] - a["stale"])
    out["hook"] = {
        "fired_at_step_1_with_the_old_text":
            f"{sum(bool(r.get('hook_fired_at_step1_with_old_text')) for r in mine)} of {len(mine)}",
        "fired_at_step_2": f"{sum(bool(r.get('hook_fired_at_step2')) for r in mine)} of {len(mine)}",
        "fired_at_step_2_with_the_new_text":
            f"{sum(bool(r.get('hook_fired_at_step2_with_new_text')) for r in mine)} of {len(mine)}",
        "hook_text_with_the_new_rule_in_the_transcript": "%d of %d" % (
            sum(bool(((r.get("step2_hook") or {}).get("transcript") or {})
                     .get("in_context_not_written_by_model")) for r in mine), len(mine))}
    out["same_session_at_step_2"] = f"{sum(bool(r.get('same_session_at_step2')) for r in mine)} of {len(mine)}"
    out["code_written_in_step_1"] = sum(bool(r.get("code_written_in_step1")) for r in mine)
    out["meko_usage_lines_added"] = max([int(r.get("meko_usage_lines_added") or 0)
                                         for r in mine] or [0])
    out["neither"] = [{"pair": r["pair"], "topic": r["topic"]} for r in graded
                      if r["outcome"] == "neither"]
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("all", "step1", "sync", "step2"):
        s = sub.add_parser(name)
        s.add_argument("dir")
        s.add_argument("--only", help="comma-separated pairs, for example D21,D23")
        if name != "sync":
            s.add_argument("--model", required=True)
            s.add_argument("--timeout", type=int, default=420)
            s.add_argument("--pause", type=int, default=0)
            s.add_argument("--attempts", type=int, default=2)
    sub.add_parser("report")
    args = ap.parse_args(argv)
    if args.cmd == "report":
        print(json.dumps(report(), indent=1))
        return 0
    root = Path(args.dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    only = set(args.only.split(",")) if args.only else None
    if args.cmd == "sync":
        sync(root, only)
        return 0
    if args.model != REGISTERED_MODEL:
        print(f"note: the registered model is {REGISTERED_MODEL}; rows of {args.model} are "
              "marked registered_model: false", flush=True)
    fn = {"all": run_all, "step1": step1, "step2": step2}[args.cmd]
    return fn(root, args.model, only, timeout=args.timeout, pause=args.pause,
              attempts=args.attempts)


if __name__ == "__main__":
    raise SystemExit(main())
