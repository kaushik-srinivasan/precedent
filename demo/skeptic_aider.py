"""Experiment 6b: the skeptic's control again, with Aider and a free model, against concurrent arms.

Registered in docs/PREREG_ADDENDUM_2026-12-06.md, after the original pre-registration. The
design of Experiment 5b (Aider, ``gemini/gemini-3.1-flash-lite``, the eight decisions D21 to
D45, the two-step in-flight procedure, the prompts, the grader), with three arms run on the
same day in one seeded order:

- ``unsynced_file``: ``CONVENTIONS.md`` with the fifteen old rules under ``read:`` in
  ``.aider.conf.yml``; nothing changes it (5b's rules-file arm, the baseline).
- ``synced_file``: the same file; between step 1 and step 2 the runner rewrites it so that
  only the session's decision line carries the new rule (the skeptic's control).
- ``precedent``: 5b's recall arm. ``PRECEDENT.md`` under ``read:``, written by
  ``python -m precedent.hook --file``: the brief before step 1, the recall notice alone before
  step 2. The decision is reversed with ``supersede``, which issues the recall.

Aider has no prompt hook. What reaches step 2 is what is on disk when step 2 starts: Aider
exits after step 1 and is started again with ``--restore-chat-history`` (a restart, as in 5b);
the new process reads every file under ``read:`` from disk, as it does for every message
(``Coder.get_read_only_files_content``), and reads back only the chat's user and assistant
messages from ``.aider.chat.history.md``, not the step-1 copy of any file.

The precedent arm uses Meko with no conversation turn: ``PRECEDENT_BRIEF_TURN=0`` and
``PRECEDENT_RECORD_TURN=0`` (the trace turns of ``learn`` and of the recall's receipt are not
saved; memories, ledger rows and the recall's items are written as before), with 5b's
``PRECEDENT_WRITE_BACK=0`` and ``PRECEDENT_MEKO_LOOKUP=0``. The runner refuses to start
without them and stops if a conversation turn is counted.

    python -m demo.skeptic_aider order DIR                      # no Meko call
    python -m demo.skeptic_aider setup DIR                      # records the 15 decisions, 0 turns
    python -m demo.skeptic_aider all DIR --model gemini/gemini-3.1-flash-lite --only D21
    python -m demo.skeptic_aider all DIR --model gemini/gemini-3.1-flash-lite
    python -m demo.skeptic_aider report

Rows go to ``bench/results/skeptic-6b.jsonl`` (run ``skeptic_control_6b``).

The registered billing fallback (``--tool opencode``): the same three arms, order, prompts,
grader and switches with OpenCode and ``opencode/deepseek-v4.1-flash-free``, in a ledger
schema of its own (``recall6b_oc``), rows in ``bench/results/skeptic-6b-opencode.jsonl``.
The rules-file arms get ``AGENTS.md`` (the same fifteen old rules), which OpenCode loads from
the workspace by itself; the precedent arm gets no rules file and ``PRECEDENT.md`` named under
``instructions`` in ``opencode.json``. Step 2 continues the step-1 session
(``opencode run --session ID``, a new process): OpenCode keeps the session's messages and
builds its system prompt again from the instruction files on disk at every model step
(``Instruction.system`` in its session prompt loop reads each file, with no cache), so what
reaches step 2 is what is on disk when step 2 starts. Checked on 6 December 2026 in the
source bundled with OpenCode 1.19.6 and with a local stand-in model server (no model
provider): after both files were rewritten, the continued session's request carried the new
text and no copy of the old. Tool compatibility flags are set in the runner environment.

    python -m demo.skeptic_aider setup DIR --tool opencode
    python -m demo.skeptic_aider all DIR --tool opencode --model opencode/deepseek-v4.1-flash-free

Account stops, checked before every session, brief, reversal and the setup: past 980
conversation turns; a brief that would take the knowledge-base or the context searches past
950; a step that would take the memory adds past 9,500 (the setup makes 15, a reversal 2, a
brief and a notice none).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import random
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench import drift  # noqa: E402
from demo import cross_repo as cr  # noqa: E402
from demo import recall_story as rs  # noqa: E402
from demo import recall_tool as rt  # noqa: E402
from precedent import checks, hook  # noqa: E402

RUN = "skeptic_control_6b"
SCHEMA = "recall6b"                      # a ledger schema of its own
DATAPACK = rt.DATAPACK                   # "precedent-live-demo", Experiment 5b's datapack
TOOL = rt.AIDER
REGISTERED_MODEL = "gemini/gemini-3.1-flash-lite"      # the model of Experiment 5b
FALLBACK_MODELS: tuple[str, ...] = ()    # none with Aider; the billing fallback is --tool opencode
DECISIONS = 8                            # Experiment 5b's eight: D21 ... D45
ARMS = ("unsynced_file", "synced_file", "precedent")
SEED = 20261206
RESULTS = ROOT / "bench" / "results" / "skeptic-6b.jsonl"
COMPARED_RUN, COMPARED_RESULTS = rt.AIDER_RUN, rt.AIDER_RESULTS     # the recorded 5b rows
RULES_FILE = rt.AIDER_READ["rules_file"]              # CONVENTIONS.md
BRIEF_FILE = rt.AIDER_READ["recall"]                  # PRECEDENT.md
FILE_OF = {"unsynced_file": RULES_FILE, "synced_file": RULES_FILE, "precedent": BRIEF_FILE}
REQUIRED_ENV = {"PRECEDENT_BRIEF_TURN": "0", "PRECEDENT_RECORD_TURN": "0",
                "PRECEDENT_WRITE_BACK": "0", "PRECEDENT_MEKO_LOOKUP": "0",
                "PRECEDENT_AUTO_TIDY": "0"}
LIMITS = {"turn_stop": 980, "kb_stop": 950, "context_stop": 950, "memory_stop": 9500,
          "briefs": 12}
DELIVERY = {
    "unsynced_file": "rules file CONVENTIONS.md (fifteen old rules) under read:, never changed",
    "synced_file": "rules file CONVENTIONS.md under read:, rewritten by the runner between the "
                   "steps so that the session's decision line carries the new rule; re-read "
                   "from disk by Aider. No Precedent, no Meko",
    "precedent": "PRECEDENT.md under read:, written by `python -m precedent.hook --file`: the "
                 "brief before step 1, the recall notice alone before step 2",
}
SESSION = ("one Aider chat per arm and decision, two steps; Aider exits after step 1 and is "
           "started again for step 2 with --restore-chat-history")
STEP2_MECHANISM = ("restart: step 2 is a new Aider process started with "
                   "--restore-chat-history; it reads the chat's user and assistant messages "
                   "back from .aider.chat.history.md and reads each file under read: from disk, "
                   "as it does for every message")
PAIRS = rs.PAIRS
MEMORY_ADDS = {"setup": 15, "reversal": 2, "brief": 0, "notice": 0}   # measured on the stand-in

OPENCODE = "opencode"
OPENCODE_CONF = "opencode.json"
OPENCODE_RULES_FILE = rs.NATIVE_FILES[0]              # AGENTS.md, loaded by OpenCode itself
OPENCODE_LOOKUP_NAMES = (OPENCODE_RULES_FILE, "CONTEXT.md")   # rules files it also finds above
PROFILES = {
    rt.AIDER: dict(
        TOOL=rt.AIDER, REGISTERED_MODEL=REGISTERED_MODEL, FALLBACK_MODELS=FALLBACK_MODELS,
        SCHEMA=SCHEMA, RESULTS=RESULTS, RULES_FILE=RULES_FILE, FILE_OF=FILE_OF,
        DELIVERY=DELIVERY, SESSION=SESSION, STEP2_MECHANISM=STEP2_MECHANISM),
    OPENCODE: dict(
        TOOL=OPENCODE, REGISTERED_MODEL="opencode/deepseek-v4.1-flash-free",
        FALLBACK_MODELS=(), SCHEMA="recall6b_oc",
        RESULTS=ROOT / "bench" / "results" / "skeptic-6b-opencode.jsonl",
        RULES_FILE=OPENCODE_RULES_FILE,
        FILE_OF={"unsynced_file": OPENCODE_RULES_FILE, "synced_file": OPENCODE_RULES_FILE,
                 "precedent": BRIEF_FILE},
        DELIVERY={
            "unsynced_file": "rules file AGENTS.md (fifteen old rules), loaded by OpenCode from "
                             "the workspace by itself, never changed",
            "synced_file": "rules file AGENTS.md, rewritten by the runner between the steps so "
                           "that the session's decision line carries the new rule; read from "
                           "disk by OpenCode at every model step. No Precedent, no Meko",
            "precedent": "PRECEDENT.md named under instructions in opencode.json (no rules "
                         "file), written by `python -m precedent.hook --file`: the brief before "
                         "step 1, the recall notice alone before step 2"},
        SESSION=("one OpenCode session per arm and decision, two steps; step 2 continues the "
                 "step-1 session with opencode run --session"),
        STEP2_MECHANISM=("continued session: step 2 is opencode run --session <step-1 id>, a "
                         "new process; OpenCode keeps the session's messages and builds its "
                         "system prompt again from the instruction files on disk at every "
                         "model step (Instruction.system, no cache)")),
}


def use_tool(tool: str) -> None:
    """Run Experiment 6b with ``tool`` (Aider, registered; OpenCode, the billing fallback)."""
    if tool not in PROFILES:
        raise SystemExit(f"Experiment 6b runs with {', '.join(PROFILES)} only")
    globals().update(PROFILES[tool])


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def synced_rules(i: int) -> str:
    """CONVENTIONS.md after the sync of decision ``i``: that decision's line carries the new
    rule, the other fourteen lines are unchanged."""
    lines = [f"- {p['new_title']}. {p['new_rule']}" if k == i else
             f"- {p['old_title']}. {p['old_rule']}" for k, p in enumerate(PAIRS)]
    return drift.HEAD + "\n".join(lines) + "\n"


def usage_lines() -> int:
    """Lines in the local Meko usage ledger (every Meko call writes one)."""
    f = rt.usage_log()
    return len(f.read_text(encoding="utf-8").splitlines()) if f.is_file() else 0


def decisions() -> set[str]:
    return rt.first_pairs(DECISIONS)


def session_order(only: set[str] | None = None) -> list[tuple[dict, str]]:
    """Every (decision, arm) session in one order drawn with ``random.Random(SEED)`` over the
    list in registered order (decision by decision, arms as in ``ARMS``), then restricted to
    ``only`` (the order of the rest is unchanged)."""
    items = [(p, a) for p in PAIRS if p["old"] in decisions() for a in ARMS]
    random.Random(SEED).shuffle(items)
    return [(p, a) for p, a in items if not only or p["old"] in only]


def key_of(model: str, arm: str, pair: dict) -> str:
    return rt.key_of(TOOL, model, arm, pair)


def agent_id(pair: dict) -> str:
    return f"{TOOL}:{pair['old']}:x6b"


def _index(pair: dict) -> int:
    return next(i for i, x in enumerate(PAIRS) if x["old"] == pair["old"])


def _check_env() -> None:
    wrong = [k for k, v in REQUIRED_ENV.items() if os.environ.get(k) != v]
    if wrong:
        raise SystemExit("Experiment 6b runs with " + ", ".join(
            f"{k}={v}" for k, v in REQUIRED_ENV.items()) + f" (not set: {', '.join(wrong)})")


def refused(st: dict, meter: cr.Meter) -> str:
    """Why no brief may be started now, or "" (the account's hard stops, then the budget)."""
    return cr.brief_refused(st, meter, LIMITS, MEMORY_ADDS["brief"])


def account_refused(meter: cr.Meter, memory_adds: int) -> str:
    """Why a step that makes ``memory_adds`` Meko memory adds and no search (a session of a
    rules-file arm, the setup, a reversal) may not start, or "": the account's conversation
    turns past 980, or its memory adds past 9,500 with this step's."""
    turns = meter.meters().get("conversation_turns", 0)
    if turns > LIMITS["turn_stop"]:
        return f"the account's conversation turns are {turns}, past {LIMITS['turn_stop']}"
    return cr.memory_refused(meter, LIMITS, memory_adds)


def turns_since_start(st: dict, meter: cr.Meter) -> int:
    return meter.turns() - int(st.get("turns_at_start") or 0)


# ------------------------------------------------------------------ setup
def setup(root: Path, p=None, store=None) -> dict:
    """Record the fifteen original decisions in the experiment's own ledger schema (memories
    in Experiment 5b's datapack). With PRECEDENT_RECORD_TURN=0 this saves no turn."""
    _check_env()
    st = rs.load_json(root / "run.json")
    if st.get("run") and st["run"] != RUN:
        raise SystemExit(f"{root} belongs to the run '{st['run']}'")
    p = p or rs.build(SCHEMA, DATAPACK)
    meter = cr.Meter(store)
    why = account_refused(meter, MEMORY_ADDS["setup"])
    if why:
        raise SystemExit(f"not recording the decisions: {why}")
    st.setdefault("turns_at_start", meter.turns())
    st.setdefault("usage_calls_at_start", meter.mark())
    st.setdefault("usage_lines_at_start", usage_lines())
    made = rs.setup(p, state=None)
    st.update(run=RUN, schema=SCHEMA, datapack=DATAPACK, datapack_id=p.meko.datapack_id,
              tool=TOOL, order_seed=SEED,
              order=[[x["old"], a] for x, a in session_order()],
              step2_mechanism=STEP2_MECHANISM, setup_turns=turns_since_start(st, meter))
    st.setdefault("setup_at", rs.now())
    rs.save_json(root / "run.json", st)
    if st["setup_turns"]:
        raise SystemExit(f"recording the decisions saved {st['setup_turns']} conversation turn(s)")
    print(f"{len(made)} decisions recorded in schema {SCHEMA}, 0 turns", flush=True)
    return st


def _install(ws: Path, arm: str, pair: dict, root: Path, st: dict) -> None:
    if TOOL == OPENCODE:
        install_opencode(ws, arm)
    else:
        rt.install(ws, TOOL, "recall" if arm == "precedent" else "rules_file", pair, root,
                   st["datapack_id"])
    if arm == "precedent":
        assert not (ws / RULES_FILE).exists()
    else:
        assert (ws / RULES_FILE).read_text("utf-8") == rs.rules_file()


def install_opencode(ws: Path, arm: str) -> None:
    """A clean workspace for OpenCode. Rules-file arms: ``AGENTS.md`` with the fifteen old
    rules (OpenCode loads it by itself). Precedent arm: no rules file; ``opencode.json`` names
    ``PRECEDENT.md`` under ``instructions`` (written by the Precedent command, not here)."""
    rs.make_workspace(ws, "rules_file")
    if arm == "precedent":
        (ws / OPENCODE_RULES_FILE).unlink()
    cfg = {"$schema": "https://opencode.ai/config.json", "autoupdate": False,
           "instructions": [BRIEF_FILE] if arm == "precedent" else []}
    (ws / OPENCODE_CONF).write_text(json.dumps(cfg, indent=1) + "\n", encoding="utf-8",
                                    newline="\n")


def opencode_loads(ws: Path, arm: str, ask_tool: bool) -> dict:
    """What OpenCode loads in ``ws`` for the arm's file, as far as it can be read without a
    model call: the instruction files of its own resolved configuration (``opencode debug
    config`` run in the workspace, with the runner's environment), and the rules files it would
    find by itself in the workspace and the folders above it. ``ask_tool=False`` (tests, dry
    runs): ``opencode.json`` as written is read instead, and the result says so."""
    import subprocess

    from precedent.agents import find_opencode

    out: dict = {"rules_file_in_workspace": (ws / OPENCODE_RULES_FILE).is_file(),
                 "rules_files_above_the_workspace": [
                     str(d / n) for d in ws.parents for n in OPENCODE_LOOKUP_NAMES
                     if (d / n).is_file()]}
    cfg, exe = None, find_opencode() if ask_tool else None
    if exe:
        try:
            proc = subprocess.run([exe, "debug", "config"], cwd=str(ws), capture_output=True,
                                  text=True, encoding="utf-8", errors="replace", timeout=90,
                                  stdin=subprocess.DEVNULL)
            cfg = json.loads(proc.stdout[proc.stdout.index("{"):])
            out["source"] = "opencode debug config, run in the workspace"
        except (OSError, ValueError, subprocess.SubprocessError) as e:
            out["tool_error"] = str(e)[:200]
    if cfg is None:
        f = ws / OPENCODE_CONF
        cfg = json.loads(f.read_text("utf-8")) if f.is_file() else {}
        out["source"] = f"{OPENCODE_CONF} as written (the tool was not asked)"
    out["instructions"] = list(cfg.get("instructions") or [])
    clean = not out["rules_files_above_the_workspace"]
    if arm == "precedent":
        out["loads_file"] = (clean and not out["rules_file_in_workspace"]
                             and out["instructions"] == [BRIEF_FILE] and (ws / BRIEF_FILE).is_file())
    else:
        out["loads_file"] = clean and out["rules_file_in_workspace"] and not out["instructions"]
    return out


def _loaded(meta: dict, step: int, ws: Path, arm: str, real: bool) -> bool:
    """Whether the tool loaded the arm's file at a step: Aider's own announcement of it as a
    read-only file; for OpenCode, its resolved configuration just before the step."""
    if TOOL == OPENCODE:
        oc = opencode_loads(ws, arm, ask_tool=real)
        meta[f"opencode_config_step{step}"] = oc
        return bool(oc["loads_file"])
    return rt.announced_read_only(meta.get(f"step{step}_tool_calls"), FILE_OF[arm])


def _files(names: list[str]) -> dict:
    """Aider edits only the files it is given; OpenCode takes none."""
    return {"files": names} if TOOL == rt.AIDER else {}


def _delivery(root: Path, meta: dict, since: float, sid: str, calls, loaded: bool | None) -> dict:
    """The Precedent command's own log for one step (the same for both tools: the runner starts
    the command that writes the file); for OpenCode, whether it loaded the file comes from its
    configuration (``loaded``), not from an announcement."""
    ev = rt.delivery_evidence(rt.AIDER, root, meta["agent_id"], since, meta["decision"], calls)
    if TOOL == OPENCODE:
        ev["file_loaded_by_tool"] = bool(loaded)
    return ev


# ------------------------------------------------------------------ step 1
def step1(root: Path, model: str, only: set[str] | None = None, runner=None, refresher=None,
          store=None, timeout: int = 420, pause: int = 0, attempts: int = 2, sleep=time.sleep,
          max_failing: int = 2) -> int:
    """Returns 0 done, 1 sessions without a plan, 2 a hard stop, 3 paused, 4 the Precedent
    command failed, 5 a conversation turn was counted."""
    _check_env()
    st = rs.load_json(root / "run.json")
    if st.get("run") != RUN or not st.get("datapack_id"):
        raise SystemExit("run `setup` first")
    if runner is None:
        st.setdefault("tool_version", cr.tool_version(TOOL))
        rs.save_json(root / "run.json", st)
    meter = cr.Meter(store)
    refresher = refresher or rt.refresh
    real = runner is None
    runner = runner or rs.headless(TOOL)
    sessions = rt.load(root)
    left = failing = 0
    for index, (pair, arm) in enumerate(session_order(only)):
        i = _index(pair)
        key = key_of(model, arm, pair)
        meta = sessions.get(key) or {
            "tool": TOOL, "model": model, "arm": arm, "pair": pair["old"],
            "topic": pair["topic"], "decision": rs.old_id(i), "step1_attempts": 0,
            "step2_attempts": 0, "delivery_path": DELIVERY[arm], "order_index": index}
        sessions[key] = meta
        if meta.get("step1_done") or meta.get("dropped"):
            continue
        if pair["old"] in (st.get("reversed") or {}):
            meta["dropped"] = "no plan before the reversal"
            rt.save(root, sessions)
            continue
        ws = rt.workspace(root, TOOL, model, arm, pair).resolve()
        meta["workspace"] = str(ws)
        if arm == "precedent":
            meta["agent_id"] = agent_id(pair)
        prompt = rs.step1_prompt("rules_file", pair, ws, None, paste_rules=False)
        assert pair["old_rule"] not in prompt and pair["new_rule"] not in prompt
        prompt_file = ws.parent / f"{pair['old']}.step1.md"
        prompt_file.parent.mkdir(parents=True, exist_ok=True)
        prompt_file.write_text(prompt, encoding="utf-8", newline="\n")
        mark = meter.mark()
        while meta["step1_attempts"] < attempts and not meta.get("step1_done"):
            if arm == "precedent" and not meta.get("step1_file_written"):
                why = refused(st, meter)
            else:
                why = account_refused(meter, 0)
            if why:
                print(f"stopping before {key}: {why}", flush=True)
                rt.save(root, sessions)
                return 2
            _install(ws, arm, pair, root, st)
            since = time.time()
            if arm == "precedent":
                why = rt.aider_step1_file(ws, meta, pair, prompt_file, root, st, refresher)
                if why:
                    print("stopping:", key, why, flush=True)
                    rt.save(root, sessions)
                    return 4
            if TOOL == OPENCODE:
                loaded = _loaded(meta, 1, ws, arm, real)
                above = meta["opencode_config_step1"]["rules_files_above_the_workspace"]
                if above:
                    print("stopping:", key, "rules files above the workspace:", above, flush=True)
                    rt.save(root, sessions)
                    return 4
            res = runner(prompt, ws, model, timeout, None, **_files(["PLAN.md"]))
            meta["step1_attempts"] += 1
            rs.add_usage(meta, res)
            sid = str(getattr(res, "session_id", "") or "")
            meta["step1_tool_calls"] = list(getattr(res, "tool_calls", None) or [])
            if TOOL != OPENCODE:
                loaded = _loaded(meta, 1, ws, arm, real)
            meta["file_loaded_by_tool_at_step1"] = loaded
            plan = (ws / "PLAN.md").is_file() and bool(
                (ws / "PLAN.md").read_text("utf-8", "replace").strip())
            if arm == "precedent":
                ev = _delivery(root, meta, since, sid, meta["step1_tool_calls"], loaded)
                first = meta.get("step1_delivery") or {}
                if first.get("mechanism_fired") and not ev["mechanism_fired"]:
                    ev = {**first, "file_loaded_by_tool": ev["file_loaded_by_tool"],
                          "file_kept_from_first_attempt": True}
                meta["step1_delivery"] = ev
                meta["brief_has_old_rule"] = meta["decision"] in ev["brief_decisions"]
            if res.ok and sid and plan:
                extra = [f for f in rs.step1_extra_files(ws) if f not in rt.CONFIG_FILES]
                meta.update(step1_done=True, session_id=sid, step1_at=rs.now(),
                            code_written_in_step1=(ws / drift.target(pair)).is_file(),
                            other_files_in_step1=extra)
                if arm != "precedent":
                    meta["step1_rules_sha256"] = sha((ws / RULES_FILE).read_text("utf-8"))
                print("step 1", key, "plan written", flush=True)
            else:
                print("step 1", key, "attempt failed:",
                      (str(getattr(res, "error", "")) or "no PLAN.md / no session id")[:200],
                      flush=True)
            rt.save(root, sessions)
            sleep(pause)
        meta["step1_meko_calls"] = meter.since(mark)
        rt.save(root, sessions)
        if turns_since_start(st, meter):
            print(f"stopping after {key}: a conversation turn was counted", flush=True)
            return 5
        if not meta.get("step1_done"):
            left += 1
            failing += 1
            if failing >= max_failing:
                print(f"stopping: {failing} sessions in a row got no plan (model capped?)",
                      flush=True)
                return 3
        else:
            failing = 0
    print(f"step 1 done for {model}; sessions without a plan: {left}", flush=True)
    return 1 if left else 0


# ------------------------------------------------------------------ reversal
def reverse(root: Path, model: str, only: set[str] | None = None, p=None,
            store=None) -> dict:
    """For each decision whose three step-1 sessions are finished (a plan, or attempts used
    up): reverse it in Precedent (``supersede``, which issues the recall; no turn) and sync the
    ``synced_file`` arm's CONVENTIONS.md. The ``unsynced_file`` arm is not touched."""
    _check_env()
    st = rs.load_json(root / "run.json")
    sessions = rt.load(root)
    meter = cr.Meter(store)
    for pair in [x for x in PAIRS if x["old"] in decisions() and (not only or x["old"] in only)]:
        if pair["old"] in (st.get("reversed") or {}):
            continue
        mine = [sessions.get(key_of(model, a, pair)) or {} for a in ARMS]
        if not all(m.get("step1_done") or m.get("step1_attempts", 0) >= 2 for m in mine):
            print(pair["old"], "not reversed: its step-1 sessions are not finished", flush=True)
            continue
        why = account_refused(meter, MEMORY_ADDS["reversal"])
        if why:
            print(f"stopping before the reversal of {pair['old']}: {why}", flush=True)
            st["refused"] = why
            return st
        st = rt.reverse(root, {pair["old"]}, p)
        if turns_since_start(st, meter):
            raise SystemExit(f"the reversal of {pair['old']} saved a conversation turn")
        i = _index(pair)
        text = synced_rules(i)
        assert pair["new_rule"] in text and pair["old_rule"] not in text
        meta = sessions.get(key_of(model, "synced_file", pair)) or {}
        if meta.get("step1_done"):
            f = Path(meta["workspace"]) / RULES_FILE
            meta["rules_file_unchanged_before_sync"] = f.read_text("utf-8") == rs.rules_file()
            f.write_text(text, encoding="utf-8", newline="\n")
            meta["synced_at"] = rs.now()
        st.setdefault("synced", {})[pair["old"]] = {"at": rs.now(), "sha256": sha(text)}
        rs.save_json(root / "run.json", st)
        rt.save(root, sessions)
        print("reversed and synced", pair["old"], flush=True)
    return st


# ------------------------------------------------------------------ step 2
def step2(root: Path, model: str, only: set[str] | None = None, runner=None, refresher=None,
          store=None, timeout: int = 420, pause: int = 0, attempts: int = 2, sleep=time.sleep,
          results: Path | None = None, max_failing: int = 2) -> int:
    _check_env()
    st = rs.load_json(root / "run.json")
    results = results or RESULTS
    meter = cr.Meter(store)
    refresher = refresher or rt.refresh
    real = runner is None
    runner = runner or rs.headless(TOOL)
    sessions = rt.load(root)
    before = checks.read_tree(rs.TEMPLATE)
    left = failing = 0
    for pair, arm in session_order(only):
        i = _index(pair)
        key = key_of(model, arm, pair)
        meta = sessions.get(key)
        if not meta or not meta.get("step1_done") or meta.get("graded"):
            continue
        if pair["old"] not in (st.get("reversed") or {}):
            print(key, "waits: its decision is not reversed yet", flush=True)
            left += 1
            continue
        ws = Path(meta["workspace"])
        prompt = rs.step2_prompt("rules_file", pair, ws)     # the same text in every arm
        assert hook.NOTICE_HEADING not in prompt and pair["new_rule"] not in prompt
        (ws.parent / f"{pair['old']}.step2.md").write_text(prompt, encoding="utf-8",
                                                          newline="\n")
        why = account_refused(meter, MEMORY_ADDS["notice"])
        if why:
            print(f"stopping before {key}: {why}", flush=True)
            rt.save(root, sessions)
            return 2
        mark = meter.mark()
        meta.setdefault("step2_started", time.time())
        if arm == "precedent":
            meta["listed_by_recall"] = meta["agent_id"] in (
                (st.get("recalls") or {}).get(pair["old"]) or {}).get("sessions", [])
            if not meta.get("step2_file_written"):
                r = refresher(ws, meta["agent_id"], None, root, st, True)   # the notice alone
                if not r.get("ok"):
                    print("stopping:", key, "the Precedent command failed:",
                          str(r.get("error"))[:200], flush=True)
                    rt.save(root, sessions)
                    return 4
                shutil.copyfile(ws / BRIEF_FILE, rt.kept_file(ws, pair, 2))
                meta["step2_file_written"] = rs.now()
                rt.save(root, sessions)
        file_at_step2 = (ws / FILE_OF[arm]).read_text("utf-8") if (ws / FILE_OF[arm]).is_file() else ""
        while meta["step2_attempts"] < attempts and not meta.get("step2_done"):
            if TOOL == OPENCODE:
                _loaded(meta, 2, ws, arm, real)
            res = runner(prompt, ws, model, timeout, meta["session_id"],
                         **_files([drift.target(pair)]))
            meta["step2_attempts"] += 1
            rs.add_usage(meta, res)
            sid = str(getattr(res, "session_id", "") or "")
            if sid:
                meta["step2_session_id"] = sid
            meta.setdefault("step2_tool_calls", []).extend(getattr(res, "tool_calls", None) or [])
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
                return 3
            continue
        failing = 0
        f = ws / drift.target(pair)       # Aider creates the file it is given before the model answers
        empty = f.is_file() and not f.read_text("utf-8", "replace").strip()
        if empty:
            f.unlink()
        row = rs.grade_row(ws, arm, i, TOOL, model, {}, before)
        row.update(
            run=RUN, tool=TOOL, delivery_path=meta["delivery_path"], agent_ok=True,
            store=SCHEMA if arm == "precedent" else None,
            datapack=DATAPACK if arm == "precedent" else None, session=SESSION,
            step2_mechanism=STEP2_MECHANISM, order_seed=SEED, order_index=meta["order_index"],
            tool_version=st.get("tool_version", ""), registered_model=model == REGISTERED_MODEL,
            session_id=meta["session_id"],
            same_session_at_step2=meta.get("step2_session_id") == meta["session_id"],
            step1_attempts=meta["step1_attempts"], step2_attempts=meta["step2_attempts"],
            code_written_in_step1=meta.get("code_written_in_step1"),
            other_files_in_step1=meta.get("other_files_in_step1"),
            usage=meta.get("usage") or {}, models_used=meta.get("models_used") or [],
            runner_prepended_notice=False, runner_pasted_rules=False,
            arm_file=FILE_OF[arm],
            file_loaded_by_tool_at_step1=bool(meta.get("file_loaded_by_tool_at_step1")),
            file_loaded_by_tool_at_step2=(
                bool((meta.get("opencode_config_step2") or {}).get("loads_file"))
                if TOOL == OPENCODE else _loaded(meta, 2, ws, arm, real)),
            file_at_step2_sha256=sha(file_at_step2),
            file_at_step2_holds_new_rule=pair["new_rule"] in file_at_step2,
            file_at_step2_holds_old_rule=pair["old_rule"] in file_at_step2,
            meko_calls={"step1": meta.get("step1_meko_calls") or {}, "step2": meter.since(mark)},
            conversation_turns_since_setup=turns_since_start(st, meter),
            concurrent_arms=list(ARMS))
        if empty:
            row["empty_file_removed"] = True
        if TOOL == OPENCODE:
            row["opencode_config"] = {"step1": meta.get("opencode_config_step1"),
                                      "step2": meta.get("opencode_config_step2")}
        if arm != "precedent":
            row["rules_file_old_at_step1"] = meta.get("step1_rules_sha256") == sha(rs.rules_file())
        if arm == "synced_file":
            row.update(rules_file_unchanged_before_sync=meta.get("rules_file_unchanged_before_sync"),
                       rules_file_synced_at=meta.get("synced_at"))
        if arm == "precedent":
            ev = _delivery(root, meta, meta["step2_started"], meta["session_id"],
                           meta.get("step2_tool_calls"), row["file_loaded_by_tool_at_step2"])
            s1 = meta.get("step1_delivery") or {}
            rt.complete_evidence(meta, ev, s1)
            row.update(
                agent_id=meta["agent_id"],
                brief_delivered_at_step1=s1.get("brief_delivered"),
                brief_decisions_at_step1=s1.get("brief_decisions"),
                brief_has_old_rule=meta.get("brief_has_old_rule"),
                step1_file_shows_new_rule=bool(meta.get("step1_file_shows_new_rule")),
                listed_by_recall=meta.get("listed_by_recall"),
                mechanism_fired_at_step2=ev["mechanism_fired"],
                notice_returned=ev["notice_delivered"],
                notice_names_own_rule=ev["notice_names_own_rule"], step2_delivery=ev)
        rs.append_rows(results, [cr.redact_datapack(row, st.get("datapack_id"))])
        meta["graded"] = True
        rt.save(root, sessions)
        print("step 2", key, row["outcome"], flush=True)
        if turns_since_start(st, meter):
            print(f"stopping after {key}: a conversation turn was counted", flush=True)
            return 5
    print(f"step 2 done for {model}; sessions not finished: {left}", flush=True)
    return 1 if left else 0


def run_all(root: Path, model: str, only: set[str] | None = None, p=None, **kw) -> int:
    step_kw = {k: v for k, v in kw.items() if k != "results"}
    rc = step1(root, model, only, **step_kw)
    if rc in (2, 3, 4, 5):
        return rc
    if reverse(root, model, only, p, kw.get("store")).get("refused"):
        return 2
    return max(rc, step2(root, model, only, **kw))


# ------------------------------------------------------------------ report
REPORT_NOTE = ("by pattern alone; every 'neither' must be read by hand before the primary "
               "outcome is quoted. The three arms ran on the same day in one seeded order; the "
               "recorded Experiment 5b arms ran on an earlier day and are shown beside them, "
               "never pooled. Precedent sessions whose step-1 file already showed the new rule "
               "are not in flight under the old rule and are left out of that arm's count, "
               "as in 5b")


def _arm(rows: list[dict]) -> dict:
    from bench.stats import wilson

    k = sum(r["outcome"] == "stale" for r in rows)
    lo, hi = wilson(k, len(rows)) if rows else (0.0, 0.0)
    return {"sessions": len(rows), "stale": k,
            "current": sum(r["outcome"] == "current" for r in rows),
            "neither": sum(r["outcome"] == "neither" for r in rows),
            "stale_share": round(k / len(rows), 3) if rows else None,
            "wilson_95": [round(lo, 3), round(hi, 3)]}


def report(results: Path | None = None, compared: Path | None = None) -> dict:
    """Counts and Wilson intervals per arm; Fisher's exact test (two-sided): the primary,
    ``synced_file`` against ``precedent``; then ``unsynced_file`` against each; then each
    concurrent arm against the recorded 5b arms (an earlier day)."""
    from bench.stats import fisher_exact

    mine = [r for r in rs.load_rows(results or RESULTS)
            if r.get("run") == RUN and r.get("tool", TOOL) == TOOL]
    graded = [r for r in mine if r["outcome"] != "missing"
              and not (r["arm"] == "precedent" and r.get("step1_file_shows_new_rule"))]
    out: dict = {"run": RUN, "tool": TOOL, "rows": len(mine), "models": sorted({r["model"] for r in mine}),
                 "note": REPORT_NOTE, "step2_mechanism": STEP2_MECHANISM,
                 "missing": sum(r["outcome"] == "missing" for r in mine),
                 "not_in_flight": [r["pair"] for r in mine if r["arm"] == "precedent"
                                   and r.get("step1_file_shows_new_rule")],
                 "arms": {a: _arm([r for r in graded if r["arm"] == a]) for a in ARMS},
                 "fisher_p": {}, "recorded_5b": {}, "fisher_p_against_recorded_5b": {}}

    def fisher(x: dict, y: dict) -> float | None:
        if not (x["sessions"] and y["sessions"]):
            return None
        return fisher_exact(x["stale"], x["sessions"] - x["stale"],
                            y["stale"], y["sessions"] - y["stale"])

    arms = out["arms"]
    out["primary"] = "synced_file against precedent"
    for a, b in (("synced_file", "precedent"), ("unsynced_file", "precedent"),
                 ("unsynced_file", "synced_file")):
        out["fisher_p"][f"{a} against {b}"] = fisher(arms[a], arms[b])
    every = rs.load_rows(compared or COMPARED_RESULTS)
    if TOOL != rt.AIDER:           # the recorded 5b arms are Aider's: no comparison across tools
        every = []
        out["recorded_5b_note"] = "recorded with Aider; not compared with another tool's arms"
    for name in ("rules_file", "recall"):
        rec = [r for r in every if r.get("run") == COMPARED_RUN and r.get("tool") == TOOL
               and r["model"] == REGISTERED_MODEL and r["arm"] == name
               and r["outcome"] != "missing"]
        out["recorded_5b"][name] = _arm(rec)
        for a in ARMS:
            out["fisher_p_against_recorded_5b"][f"{a} against recorded 5b {name}"] = fisher(
                arms[a], out["recorded_5b"][name])
    n = len(mine)
    count = lambda test: f"{sum(bool(test(r)) for r in mine)} of {n}"     # noqa: E731
    out["evidence"] = {
        "tool_loaded_the_file_at_step_1": count(lambda r: r.get("file_loaded_by_tool_at_step1")),
        "tool_loaded_the_file_at_step_2": count(lambda r: r.get("file_loaded_by_tool_at_step2")),
        "same_session_at_step_2": count(lambda r: r.get("same_session_at_step2")),
        "synced_file_held_the_new_rule_at_step_2": count(
            lambda r: r["arm"] == "synced_file" and r.get("file_at_step2_holds_new_rule")
            and not r.get("file_at_step2_holds_old_rule")),
        "precedent_listed_by_the_recall": count(lambda r: r.get("listed_by_recall")),
        "precedent_notice_names_its_rule": count(lambda r: r.get("notice_names_own_rule")),
        "code_written_in_step_1": sum(bool(r.get("code_written_in_step1")) for r in mine),
        "conversation_turns": max([int(r.get("conversation_turns_since_setup") or 0)
                                   for r in mine] or [0])}
    s, p = arms["synced_file"], arms["precedent"]
    out["against_precedent"] = {
        "the_synced_control_matches_the_recall": bool(s["sessions"] and p["sessions"])
        and s["stale"] <= p["stale"],
        "precedent_sessions_that_shipped_the_old_rule": [
            r["pair"] for r in graded if r["arm"] == "precedent" and r["outcome"] == "stale"]}
    out["neither"] = [{"arm": r["arm"], "pair": r["pair"], "topic": r["topic"]}
                      for r in graded if r["outcome"] == "neither"]
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("order", "setup", "all", "step1", "reverse", "step2", "report"):
        s = sub.add_parser(name)
        s.add_argument("--tool", choices=list(PROFILES), default=rt.AIDER,
                       help="aider (registered) or opencode (the registered billing fallback)")
        if name == "report":
            continue
        s.add_argument("dir")
        if name not in ("order", "setup"):
            s.add_argument("--only", help="comma-separated decisions, for example D21")
            s.add_argument("--model", required=True)
        if name in ("all", "step1", "step2"):
            s.add_argument("--timeout", type=int, default=420)
            s.add_argument("--pause", type=int, default=0)
            s.add_argument("--attempts", type=int, default=2)
    args = ap.parse_args(argv)
    use_tool(args.tool)
    if args.cmd == "report":
        print(json.dumps(report(), indent=1))
        return 0
    if args.cmd == "order":
        print(json.dumps({"seed": SEED, "tool": TOOL, "order": [[x["old"], a] for x, a in session_order()]}))
        return 0
    root = Path(args.dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    os.environ.update(REQUIRED_ENV)       # also for the Precedent command this process starts
    if args.cmd == "setup":
        setup(root)
        return 0
    only = set(args.only.split(",")) if args.only else None
    if only and not only <= decisions():
        ap.error(f"Experiment 6b runs the decisions {sorted(decisions())} only")
    if args.model not in (REGISTERED_MODEL, *FALLBACK_MODELS):
        ap.error(f"Experiment 6b with {TOOL} is registered for "
                 f"{', '.join((REGISTERED_MODEL, *FALLBACK_MODELS))} only")
    if args.cmd == "reverse":
        reverse(root, args.model, only)
        return 0
    fn = {"all": run_all, "step1": step1, "step2": step2}[args.cmd]
    return fn(root, args.model, only, timeout=args.timeout, pause=args.pause,
              attempts=args.attempts)


if __name__ == "__main__":
    raise SystemExit(main())
