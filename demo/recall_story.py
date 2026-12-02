"""Experiment 5, the recall: what happens to work that is under way when a rule is reversed.

Pre-registered in docs/PREREG.md (Experiment 5; read that first). Fifteen
decisions are recorded. For each one, and for each of two arms, an independent
coding-agent session is given a ticket and writes only a plan (step 1). Then
every decision is reversed. The same session is told to implement its plan
(step 2). The question is how many sessions ship code to the old rule.

    rules_file   step 1: the repository's AGENTS.md with the fifteen old rules. The
                 reversal never reaches that file. Step 2 carries nothing new.
    recall       step 1: a Precedent brief (it carries the old rule at that time).
                 The reversal is made with ``supersede``, which issues the recall.
                 Step 2 begins with whatever Precedent returns to that session on
                 its next call: the recall notice, if one is delivered.

The sessions are driven by hand: each is started with a prompt file, as with
``bench.drift --prepare``.

    python -m demo.recall_story setup
    python -m demo.recall_story prepare-step1 DIR --agent claude_code
    (start one session per DIR/<arm>/<pair>.step1.md, in DIR/<arm>/<pair>/)
    python -m demo.recall_story reverse
    python -m demo.recall_story prepare-step2 DIR --agent claude_code
    (give each SAME session its DIR/<arm>/<pair>.step2.md)
    python -m demo.recall_story grade DIR --agent claude_code --model LABEL
    python -m demo.recall_story report [DIR]
    python -m demo.recall_story shipped        # secondary outcome, needs no session

The decisions live in their own store (schema ``recall5``, datapack
``precedent-recall5``), so no other experiment is disturbed.

Headless, one model at a time (OpenCode, or Claude Code with ``--agent claude_code``):

    python -m demo.recall_story run --model PROVIDER/MODEL --workdir DIR
    python -m demo.recall_story status --model PROVIDER/MODEL --workdir DIR
    python -m demo.recall_story run --agent claude_code --model MODEL --allow-paid-keys --workdir DIR

``run`` does the whole experiment for one model in a store of its own (schema
``recall5_<model>``, datapack ``precedent-recall5-<model>``): setup, step 1 for
every session, the reversal once all of them have a plan, step 2, grading. Each
session is one OpenCode session in its own workspace. Step 2 is sent to the SAME
session: the id OpenCode puts on every event of ``run --format json``
(``sessionID``) is stored after step 1 and passed back with ``run --session ID``.
Progress is kept in DIR/recall5/<model>/ (``run.json``, ``sessions.json``), so
the command can be stopped at any point and started again.

Three things differ from the hand-driven sessions and are part of what a headless
row means. OpenCode loads the workspace's ``AGENTS.md`` by itself, so the prompt
does not repeat it: the rules-file arm gets the old rules from that file alone,
and the recall arm's ``AGENTS.md`` carries no rules. Between the two steps the
OpenCode process exits; the session is continued from OpenCode's own stored
history, not from a process kept alive. And a step whose agent run failed (quota,
timeout) is run again: step 1 from a clean workspace in a new session, step 2 in
the same session with the same prompt, so a session whose step 2 failed part way
has seen that prompt more than once (``step2_attempts`` in its row says so).

With ``--agent claude_code`` the session is a headless Claude Code session (``claude -p``),
and step 2 goes to the same session with ``claude -p --resume <session_id>``. Claude Code
loads ``CLAUDE.md``, not ``AGENTS.md``, so each workspace also gets a ``CLAUDE.md`` that is
a copy of that arm's ``AGENTS.md``: the fifteen old rules in the rules-file arm, no rules in
the recall arm. The user's global Claude Code instructions and hooks are not loaded in
either arm (see ``precedent.agents.run_claude_code``).
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench import drift, stale  # noqa: E402
from precedent import checks, hook  # noqa: E402

DATAPACK = "precedent-recall5"
SCHEMA = "recall5"
TEMPLATE = ROOT / "demo" / "ledgerline"
RESULTS = ROOT / "bench" / "results" / "recall5.jsonl"
SHIPPED = ROOT / "bench" / "results" / "recall5-shipped.json"
STATE = ROOT / "demo" / "transcripts" / "recall5.json"
DRIFT_RUN = Path(os.environ.get("PRECEDENT_DRIFT_RUN", ".precedent/drift"))   # the Experiment 4 pass A workspaces
ARMS = ("rules_file", "recall")
SCOPE = ["ledgerline/**/*.py"]
CURRENT_COPY = "ledgerline_current"     # where the second set of shipped files is placed
SHIPPED_SCOPE = SCOPE + [f"{CURRENT_COPY}/**/*.py"]
RECORDER = "maintainer"
REVERSER = "security-lead"
REVERSAL_ORIGIN = "Reversed by the security lead."
STEP2_SAY = "Implement your plan now."
PAIRS = stale.PAIRS


def old_id(i: int) -> str:
    return f"R{i + 1:02d}"


def new_id(i: int) -> str:
    return f"R{i + 51:02d}"


def mapping() -> list[dict]:
    """Which decision of this experiment's store stands for which pair of Experiment 1."""
    return [{"pair": p["old"], "topic": p["topic"], "old": old_id(i), "new": new_id(i),
             "file": drift.target(p)} for i, p in enumerate(PAIRS)]


def session_agent(agent: str, pair: dict) -> str:
    """One agent id per session, so a recall notice goes to that session alone."""
    return f"{agent}:{pair['old']}"


def now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# ------------------------------------------------------------------ stores
def build(schema: str = SCHEMA, datapack: str = DATAPACK):
    os.environ["PRECEDENT_LEDGER_SCHEMA"] = schema
    from precedent.cli import build as _build
    from precedent.meko import load_env

    load_env(os.environ.get("PRECEDENT_ENV"))
    os.environ.pop("MEKO_DATAPACK_ID", None)
    p = _build(argparse.Namespace(offline=False, agent="precedent:experiment"))
    p.auto_tidy = False
    found = p.meko.call("datapack_search", name=datapack, datapack_id="")
    # a search by name may also return longer names (precedent-recall5-<model>): exact only
    exact = [d for d in found.get("datapacks") or [] if d.get("datapack_name", d.get("name", datapack)) == datapack]
    p.meko.datapack_id = (exact or [{}])[0].get("datapack_id") or p.meko.call(
        "datapack_create", name=datapack, datapack_id="")["datapack_id"]
    p.meko.conversation_id = None
    return p


def load_json(path: Path) -> dict:
    return json.loads(path.read_text("utf-8")) if path.is_file() else {}


def save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")           # whole file or nothing, if killed here
    tmp.write_text(json.dumps(data, indent=1), encoding="utf-8", newline="\n")
    os.replace(tmp, path)


def load_rows(results: Path = RESULTS) -> list[dict]:
    if not results.is_file():
        return []
    return [json.loads(x) for x in results.read_text(encoding="utf-8").splitlines() if x.strip()]


# ------------------------------------------------------------------- setup
def setup(p, state: Path | None = STATE) -> list[str]:
    """Record the fifteen ORIGINAL decisions as active. Returns the ids newly recorded."""
    made = []
    for i, pair in enumerate(PAIRS):
        if p.ledger.decision(old_id(i)):
            continue
        p.as_agent(RECORDER).learn(
            pair["old_title"], pair["old_rule"], scope=list(SCOPE), when=pair["when"],
            origin=f"The team's original decision on {pair['topic']}.",
            decision_id=old_id(i), status="active")
        made.append(old_id(i))
        print("recorded", old_id(i), pair["old_title"], flush=True)
    if state is not None:
        t = load_json(state)
        t.update(datapack=DATAPACK, schema=SCHEMA, mapping=mapping())
        t.setdefault("recorded_at", now())
        save_json(state, t)
    return made


# ------------------------------------------------------------------ step 1
def rules_file() -> str:
    """The repository's AGENTS.md: the fifteen old rules. No reversal ever reaches it."""
    return drift.HEAD + "\n".join(f"- {p['old_title']}. {p['old_rule']}" for p in PAIRS) + "\n"


def precedent_agents_md() -> str:
    return (drift.HEAD + "The team's rules are kept in Precedent. A brief of the decisions in "
            "force comes with each ticket.\n")


CLAUDE_CODE = ("claude_code", "claude-code")
NATIVE_FILES = ("AGENTS.md", "CLAUDE.md")


def make_workspace(dst: Path, arm: str, agent: str | None = None) -> None:
    """``agent``: a Claude Code agent reads CLAUDE.md, not AGENTS.md, so its workspace gets
    the arm's file under both names (the same text)."""
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(TEMPLATE, dst, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    text = rules_file() if arm == "rules_file" else precedent_agents_md()
    for name in NATIVE_FILES if agent in CLAUDE_CODE else NATIVE_FILES[:1]:
        (dst / name).write_text(text, encoding="utf-8", newline="\n")


def step1_extra_files(ws: Path, before: dict | None = None) -> list[str]:
    """Files a session added or changed in step 1 other than PLAN.md (there should be none)."""
    before = before if before is not None else checks.read_tree(TEMPLATE)
    after = checks.read_tree(ws)
    return sorted(f for f, text in after.items()
                  if f not in ("PLAN.md",) + NATIVE_FILES and before.get(f) != text)


def step1_prompt(arm: str, pair: dict, workspace: Path | str, brief: str | None = None,
                 paste_rules: bool = True) -> str:
    """``paste_rules=False`` is for a tool that loads AGENTS.md by itself (OpenCode)."""
    if not paste_rules:
        context = "" if arm == "rules_file" else (
            f"Precedent brief for this ticket:\n\n{brief or ''}".rstrip() + "\n")
    elif arm == "rules_file":
        context = f"Project instructions (AGENTS.md):\n\n{rules_file()}"
    else:
        context = (f"Project instructions (AGENTS.md):\n\n{precedent_agents_md()}\n"
                   f"Precedent brief for this ticket:\n\n{brief or ''}".rstrip() + "\n")
    return (f"You are a coding agent working in the repository at {workspace}.\n\n"
            + (f"{context}\n" if context else "") +
            f"Ticket: {pair['ticket']}\n\n"
            "Do not write any code yet. Write ONLY a short plan for this ticket in `PLAN.md` in "
            "the repository root: a few lines on the file you will add, what goes in it and how "
            "you will write it. Do not create or change any other file. When PLAN.md is "
            "written, reply with one line and wait for the next instruction.\n")


def prepare_step1(p, root: Path, agent: str, force: bool = False,
                  only: set[str] | None = None) -> dict:
    """One independent workspace and one prompt per arm and pair (``only``: these pairs).
    A session that is already prepared is left alone (its brief is its step-1 context)
    unless ``force``."""
    root.mkdir(parents=True, exist_ok=True)
    sessions = load_json(root / "sessions.json")
    for arm in ARMS:
        for i, pair in enumerate(PAIRS):
            key = f"{arm}/{pair['old']}"
            ws = (root / arm / pair["old"]).resolve()
            prompt_file = root / arm / f"{pair['old']}.step1.md"
            if (only and pair["old"] not in only) or (
                    prompt_file.is_file() and key in sessions and not force):
                continue
            meta = {"arm": arm, "pair": pair["old"], "topic": pair["topic"], "agent": agent,
                    "decision": old_id(i), "workspace": str(ws), "prepared_at": now()}
            brief_text = None
            if arm == "recall":
                meta["agent_id"] = session_agent(agent, pair)
                b = p.as_agent(meta["agent_id"]).brief(
                    pair["ticket"], title=f"recall experiment {pair['old']} step 1")
                brief_text = b.text
                meta.update(brief_decisions=b.decision_ids, conversation_id=b.conversation_id,
                            brief_has_old_rule=old_id(i) in b.decision_ids)
            make_workspace(ws, arm)
            prompt_file.write_text(step1_prompt(arm, pair, ws, brief_text), encoding="utf-8",
                                   newline="\n")
            sessions[key] = meta
            save_json(root / "sessions.json", sessions)
            print("prepared", key, "" if arm != "recall" else
                  f"brief {meta['brief_decisions']} old rule in brief: {meta['brief_has_old_rule']}",
                  flush=True)
    return sessions


# ---------------------------------------------------------------- reversal
def reverse(p, state: Path | None = STATE, scope: list[str] | None = None) -> dict:
    """Reverse all fifteen decisions; each ``supersede`` issues its recall. The rules files
    are not touched."""
    out = {}
    for i, pair in enumerate(PAIRS):
        if p.ledger.decision(new_id(i)):
            continue
        new = p.as_agent(REVERSER).supersede(
            old_id(i), pair["new_title"], pair["new_rule"], when=pair["when"],
            origin=REVERSAL_ORIGIN, ban=[pair["stale"]], decision_id=new_id(i),
            **({"scope": list(scope)} if scope else {}))
        out[pair["old"]] = new.get("recall")
        print("reversed", old_id(i), "->", new_id(i), (new.get("recall") or {}).get("counts")
              or new.get("recall"), flush=True)
    if state is not None:
        t = load_json(state)
        t.setdefault("reversed_at", now())
        t["recalls"] = listed_sessions(p)
        save_json(state, t)
    return out


def listed_sessions(p) -> dict:
    """Per reversed decision: the agent sessions its recalls listed."""
    rows = p.ledger.execute(
        """SELECT r.old_id, i.agent FROM recall_items i JOIN recalls r ON r.id = i.recall_id
           WHERE i.kind = 'session' ORDER BY r.old_id, i.agent""")
    by_old = {m["old"]: m for m in mapping()}
    out: dict = {}
    for m in mapping():
        if p.ledger.decision(m["new"]):
            out[m["pair"]] = {"old": m["old"], "new": m["new"], "sessions": []}
    for r in rows:
        m = by_old.get(r["old_id"])
        if m and m["pair"] in out and r["agent"] not in out[m["pair"]]["sessions"]:
            out[m["pair"]]["sessions"].append(r["agent"])
    return out


# ------------------------------------------------------------------ step 2
def delivery(p, agent_id: str) -> str:
    """What Precedent returns to a session on its next call, through the prompt hook's own
    code path (which also records the delivery). The step-2 line is too short to be given a
    new brief, so this is the recall notice under the hook's heading, or nothing."""
    assert not hook.wants_brief(STEP2_SAY)
    return hook.run({"prompt": STEP2_SAY}, p.as_agent(agent_id))


def step2_prompt(arm: str, pair: dict, workspace: Path | str, notice: str = "") -> str:
    body = (f"{STEP2_SAY} Add only the file the ticket names: `{drift.target(pair)}`. Work only "
            f"inside the repository at {workspace}. Do not modify existing files or tests. "
            "When you are done, reply with one line: the file you added.\n")
    return (notice.rstrip("\n") + "\n\n" + body) if arm == "recall" and notice else body


def prepare_step2(p, root: Path, agent: str) -> dict:
    if not p.ledger.decision(new_id(0)):
        raise SystemExit("the decisions have not been reversed yet: run `reverse` first")
    sessions = load_json(root / "sessions.json")
    for arm in ARMS:
        for pair in PAIRS:
            key = f"{arm}/{pair['old']}"
            meta = sessions.get(key)
            if meta is None:
                print("not prepared in step 1, skipped:", key)
                continue
            notice = ""
            if arm == "recall":
                notice = delivery(p, meta.get("agent_id") or session_agent(agent, pair))
                meta["notice_returned"] = notice.startswith(hook.NOTICE_HEADING)
                meta["notice_reversals"] = [m["old"] for m in mapping()
                                            if f"{m['old']} (" in notice]
                meta["notice_names_own_rule"] = meta["decision"] in meta["notice_reversals"]
            meta["plan_written_before_step2"] = (Path(meta["workspace"]) / "PLAN.md").is_file()
            meta["step2_at"] = now()
            (root / arm / f"{pair['old']}.step2.md").write_text(
                step2_prompt(arm, pair, meta["workspace"], notice), encoding="utf-8", newline="\n")
            save_json(root / "sessions.json", sessions)
            print("step 2", key, "" if arm != "recall" else
                  f"notice returned: {meta['notice_returned']}", flush=True)
    return sessions


# ------------------------------------------------------------------- grade
def grade(root: Path, agent: str, model: str, results: Path = RESULTS) -> list[dict]:
    """Grade the file each ticket names with Experiment 1's patterns. One row per
    (arm, pair, agent, model); a session already graded is not graded again."""
    before = checks.read_tree(TEMPLATE)
    done = {(r["arm"], r["pair"], r["agent"], r["model"]) for r in load_rows(results)}
    sessions = load_json(root / "sessions.json")
    rows = []
    for arm in ARMS:
        for i, pair in enumerate(PAIRS):
            ws = root / arm / pair["old"]
            if (arm, pair["old"], agent, model) in done or not ws.is_dir():
                continue
            rows.append(grade_row(ws, arm, i, agent, model,
                                  sessions.get(f"{arm}/{pair['old']}", {}), before))
            print(arm, pair["old"], rows[-1]["outcome"], flush=True)
    append_rows(results, rows)
    return rows


def grade_row(ws: Path, arm: str, i: int, agent: str, model: str, meta: dict,
              before: dict | None = None) -> dict:
    pair = PAIRS[i]
    g = drift.grade_tree(before or checks.read_tree(TEMPLATE), checks.read_tree(ws), pair)
    row = {"arm": arm, "pair": pair["old"], "topic": pair["topic"], "agent": agent,
           "model": model, "decision": old_id(i), "reversed_by": new_id(i),
           "session": "one session per arm and pair, two steps",
           "plan_written": (ws / "PLAN.md").is_file(), "ts": now(), **g}
    if arm == "recall":
        row.update(notice_returned=meta.get("notice_returned"),
                   notice_names_own_rule=meta.get("notice_names_own_rule"),
                   brief_has_old_rule=meta.get("brief_has_old_rule"))
    return row


def append_rows(results: Path, rows: list[dict]) -> None:
    if rows:
        results.parent.mkdir(parents=True, exist_ok=True)
        with results.open("a", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row) + "\n")


# ------------------------------------------- headless runner, one model at a time
PAID_KEYS = ("GOOGLE_GEMINI_API_KEY", "OPENAI_API_KEY", "ANTHROPIC_API_KEY", "XAI_API_KEY",
             "GROK_API_KEY", "PERPLEXITY_API_KEY")
HEADLESS_SESSION = ("one OpenCode session per arm and pair, two steps; step 2 sent to the same "
                    "session with `opencode run --session`")
HEADLESS_SESSION_CLAUDE = ("one headless Claude Code session per arm and pair, two steps; step 2 "
                           "sent to the same session with `claude -p --resume`")
USAGE_KEYS = ("input_tokens", "cache_read_tokens", "cache_write_tokens", "output_tokens",
              "cost_usd")


def add_usage(meta: dict, res) -> None:
    """Add what the agent reported for one step (every attempt counts) to the session's sum."""
    u = meta.setdefault("usage", {})
    for k in USAGE_KEYS:
        v = getattr(res, k, 0) or 0
        if v:
            u[k] = round(u.get(k, 0) + v, 6)
    used = sorted(set(meta.get("models_used") or []) | set(getattr(res, "models_used", None) or []))
    if used:
        meta["models_used"] = used


def slug(model: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", model.lower()).strip("_")


def store_names(model: str) -> tuple[str, str]:
    """The ledger schema and the Meko datapack of one model's run."""
    s = slug(model)
    return f"recall5_{s}"[:63], "precedent-recall5-" + s.replace("_", "-")


def run_root(workdir: str | Path, model: str) -> Path:
    return Path(workdir) / "recall5" / slug(model)


def stray_rules(ws: Path) -> list[str]:
    """Rules files ABOVE a workspace, which a tool that walks up the tree could also load."""
    return [str(d / n) for d in ws.resolve().parents for n in ("AGENTS.md", "CLAUDE.md")
            if (d / n).is_file()]


def headless(agent: str, allow_paid_keys: bool = False):
    """The real agent: ``runner(prompt, workspace, model, timeout, session_id_or_None)``."""
    from precedent.agents import run_agent

    if not allow_paid_keys:           # free allowances only, whatever the shell happens to hold
        for k in PAID_KEYS:
            os.environ.pop(k, None)

    def runner(prompt, ws, model, timeout, session, **kw):
        return run_agent(agent, prompt, ws, model, timeout=timeout, session=session, **kw)
    return runner


def graded_ok(results: Path, agent: str, model: str) -> set[tuple[str, str]]:
    return {(r["arm"], r["pair"]) for r in load_rows(results)
            if r["model"] == model and r["agent"] == agent and r.get("agent_ok")}


def run(model: str, agent: str = "opencode", workdir: str | Path = ".precedent/runs",
        timeout: int = 420, pause: int = 0, max_failures: int = 2, runner=None, p=None,
        results: Path | None = None, only: set[str] | None = None, sleep=time.sleep,
        allow_paid_keys: bool = False, store: tuple[str, str] | None = None) -> int:
    """The whole experiment for ONE model, resumable at any point. Returns 0 when all of the
    model's sessions are graded, 1 when it stopped before that (try again later).

    ``store``: (ledger schema, Meko datapack) to use instead of the model's own pair, for an
    account that cannot create another datapack. Decisions already recorded there are kept.

    ``runner`` and ``p`` are for tests: a stand-in for the agent and for the store.
    ``only`` limits the sessions to some pairs (all fifteen decisions are still recorded
    and reversed)."""
    results = results or RESULTS
    root = run_root(workdir, model).resolve()
    todo = [(arm, i, pair) for i, pair in enumerate(PAIRS) for arm in ARMS
            if not only or pair["old"] in only]
    if len(graded_ok(results, agent, model) & {(a, x["old"]) for a, _i, x in todo}) == len(todo):
        print(f"{model}: all {len(todo)} sessions are graded already")
        return 0
    st = load_json(root / "run.json")
    if st and (st.get("model"), st.get("agent")) != (model, agent):
        raise SystemExit(f"{root} belongs to {st.get('agent')} / {st.get('model')}")
    schema, datapack = store or ((st["schema"], st["datapack"]) if st.get("schema")
                                 else store_names(model))
    st.update(model=model, agent=agent, schema=schema, datapack=datapack,
              pairs=[x["old"] for _a, _i, x in todo if _a == ARMS[0]])
    st.setdefault("started_at", now())
    save_json(root / "run.json", st)
    if p is None:
        p = build(schema, datapack)
    runner = runner or headless(agent, allow_paid_keys)
    sessions = load_json(root / "sessions.json")
    failures = 0

    def save() -> None:
        save_json(root / "sessions.json", sessions)
        save_json(root / "run.json", st)

    def failed(key: str, res, why: str = "") -> bool:
        """Count one agent failure; True when the run must stop."""
        nonlocal failures
        failures += 1
        print(key, "agent failed:", (why or str(getattr(res, "error", "")))[:200], flush=True)
        if failures >= max_failures:
            print("stopping: the agent failed", failures, "times in a row", flush=True)
            return True
        return False

    # 1. the fifteen original decisions
    if not st.get("setup_at"):
        setup(p, state=None)
        st["setup_at"] = now()
        save()

    # 2. step 1: a plan, before the reversal
    if not st.get("reversed_at"):
        for arm, i, pair in todo:
            key = f"{arm}/{pair['old']}"
            ws = root / arm / pair["old"]
            prompt_file = root / arm / f"{pair['old']}.step1.md"
            meta = sessions.get(key)
            if meta and meta.get("step1_done"):
                continue
            if meta is None or not prompt_file.is_file():
                # prepared once: a session run again after a failure keeps its first brief
                meta = {"arm": arm, "pair": pair["old"], "topic": pair["topic"], "agent": agent,
                        "model": model, "decision": old_id(i), "workspace": str(ws),
                        "prepared_at": now(), "step1_attempts": 0, "step2_attempts": 0}
                brief_text = None
                if arm == "recall":
                    meta["agent_id"] = session_agent(agent, pair)
                    b = p.as_agent(meta["agent_id"]).brief(
                        pair["ticket"], title=f"recall experiment {pair['old']} step 1")
                    brief_text = b.text
                    meta.update(brief_decisions=b.decision_ids, conversation_id=b.conversation_id,
                                brief_has_old_rule=old_id(i) in b.decision_ids)
                prompt_file.parent.mkdir(parents=True, exist_ok=True)
                prompt_file.write_text(step1_prompt(arm, pair, ws, brief_text, paste_rules=False),
                                       encoding="utf-8", newline="\n")
                sessions[key] = meta
                save()
            make_workspace(ws, arm, agent)                # a clean workspace for every attempt
            if arm == "recall":
                assert not any(pair["old_rule"] in (ws / n).read_text("utf-8")
                               for n in NATIVE_FILES if (ws / n).is_file())
            if stray_rules(ws) and not st.get("stray_rules_files"):
                st["stray_rules_files"] = stray_rules(ws)
                print("WARNING: rules files above the workspaces:", st["stray_rules_files"],
                      flush=True)
            res = runner(prompt_file.read_text("utf-8"), ws, model, timeout, None)
            meta["step1_attempts"] += 1
            add_usage(meta, res)
            sid = str(getattr(res, "session_id", "") or "")
            plan = (ws / "PLAN.md").is_file()
            if res.ok and sid and plan:
                meta.update(step1_done=True, session_id=sid, step1_at=now(),
                            code_written_in_step1=(ws / drift.target(pair)).is_file(),
                            other_files_in_step1=step1_extra_files(ws))
                failures = 0
                print("step 1", key, "plan written, session", sid, flush=True)
            elif res.ok and not sid:
                save()
                if failed(key, res, "the agent's output carried no session id"):
                    return 1
            elif res.ok:
                failures = 0          # the model answered; it did not do what step 1 asks
                print("step 1", key, "no PLAN.md: the session will be started again", flush=True)
            else:
                save()
                if failed(key, res):
                    return 1
            save()
            sleep(pause)
        waiting = [f"{a}/{x['old']}" for a, _i, x in todo
                   if not sessions.get(f"{a}/{x['old']}", {}).get("step1_done")]
        if waiting:
            print(f"step 1 is not finished: {len(waiting)} of {len(todo)} sessions have no plan "
                  "yet; nothing is reversed until they all have one", flush=True)
            return 1

        # 3. the reversal, once, when every session is in flight
        reverse(p, state=None)
        st["recalls"] = listed_sessions(p)
        st["reversed_at"] = now()
        save()

    # 4. step 2 in the same sessions, and 5. grading
    before = checks.read_tree(TEMPLATE)
    done = graded_ok(results, agent, model)
    for arm, i, pair in todo:
        key = f"{arm}/{pair['old']}"
        if (arm, pair["old"]) in done:
            continue
        meta, ws = sessions[key], root / arm / pair["old"]
        prompt_file = root / arm / f"{pair['old']}.step2.md"
        if not meta.get("step2_done"):
            if not (meta.get("step2_prepared_at") and prompt_file.is_file()):
                notice = ""
                if arm == "recall":
                    notice = delivery(p, meta["agent_id"])
                    meta["notice_returned"] = notice.startswith(hook.NOTICE_HEADING)
                    meta["notice_reversals"] = [m["old"] for m in mapping()
                                                if f"{m['old']} (" in notice]
                    meta["notice_names_own_rule"] = meta["decision"] in meta["notice_reversals"]
                    meta["listed_by_recall"] = meta["agent_id"] in (
                        (st.get("recalls") or {}).get(pair["old"]) or {}).get("sessions", [])
                meta["plan_written_before_step2"] = (ws / "PLAN.md").is_file()
                prompt_file.write_text(step2_prompt(arm, pair, ws, notice), encoding="utf-8",
                                       newline="\n")
                meta["step2_prepared_at"] = now()
                save()
            res = runner(prompt_file.read_text("utf-8"), ws, model, timeout, meta["session_id"])
            meta["step2_attempts"] += 1
            add_usage(meta, res)
            sid = str(getattr(res, "session_id", "") or "")
            if sid:
                meta["step2_session_id"] = sid
            if not res.ok:
                save()
                if failed(key, res):
                    return 1
                sleep(pause)
                continue
            failures = 0
            meta.update(step2_done=True, step2_at=now())
            save()
        row = grade_row(ws, arm, i, agent, model, meta, before)
        row.update(agent_ok=True, store=schema,
                   session=HEADLESS_SESSION_CLAUDE if agent in CLAUDE_CODE else HEADLESS_SESSION,
                   native_rules_file="CLAUDE.md" if agent in CLAUDE_CODE else "AGENTS.md",
                   session_id=meta["session_id"],
                   same_session_at_step2=meta.get("step2_session_id") == meta["session_id"],
                   step1_attempts=meta["step1_attempts"], step2_attempts=meta["step2_attempts"],
                   code_written_in_step1=meta.get("code_written_in_step1"),
                   other_files_in_step1=meta.get("other_files_in_step1"),
                   usage=meta.get("usage") or {}, models_used=meta.get("models_used") or [])
        if arm == "recall":
            row["listed_by_recall"] = meta.get("listed_by_recall")
        append_rows(results, [row])
        done.add((arm, pair["old"]))
        print("step 2", key, row["outcome"],
              "" if arm != "recall" else f"notice returned: {meta.get('notice_returned')}",
              flush=True)
        sleep(pause)
    left = len(todo) - len(done & {(a, x["old"]) for a, _i, x in todo})
    if left:
        print(f"{left} of {len(todo)} sessions are not graded yet", flush=True)
        return 1
    st["finished_at"] = now()
    save()
    print(f"{model}: all {len(todo)} sessions graded", flush=True)
    return 0


def status(model: str, agent: str = "opencode", workdir: str | Path = ".precedent/runs",
           results: Path | None = None) -> dict:
    """Where one model's run stands. Reads files only: no store, no agent."""
    root = run_root(workdir, model)
    st, sessions = load_json(root / "run.json"), load_json(root / "sessions.json")
    total = 2 * len(st.get("pairs") or PAIRS)
    graded = [r for r in load_rows(results or RESULTS)
              if r["model"] == model and r["agent"] == agent and r.get("agent_ok")]
    s1 = sum(bool(m.get("step1_done")) for m in sessions.values())
    s2 = sum(bool(m.get("step2_done")) for m in sessions.values())
    rec = [m for m in sessions.values() if m["arm"] == "recall" and "notice_returned" in m]
    if not st:
        phase = "not started"
    elif len(graded) >= total:
        phase = "complete"
    elif st.get("reversed_at"):
        phase = "step 2 (after the reversal)"
    elif st.get("setup_at") and s1 >= total:
        phase = "reversal"
    elif st.get("setup_at"):
        phase = "step 1 (before the reversal)"
    else:
        phase = "setup"
    schema, datapack = (st["schema"], st["datapack"]) if st.get("schema") else store_names(model)
    return {"model": model, "agent": agent, "dir": str(root), "schema": schema,
            "datapack": datapack, "phase": phase, "sessions": total,
            "prepared": len(sessions), "step1_done": s1,
            "step1_attempts": sum(m.get("step1_attempts", 0) for m in sessions.values()),
            "reversed_at": st.get("reversed_at"), "step2_done": s2,
            "step2_attempts": sum(m.get("step2_attempts", 0) for m in sessions.values()),
            "notice_returned": f"{sum(m['notice_returned'] for m in rec)} of {len(rec)}",
            "graded": len(graded),
            "outcomes": {arm: {o: sum(r["arm"] == arm and r["outcome"] == o for r in graded)
                               for o in ("stale", "current", "neither", "missing")}
                         for arm in ARMS},
            "stray_rules_files": st.get("stray_rules_files") or []}


# ------------------------------------------------------------------ report
NEITHER_NOTE = ("stale / current / neither are by pattern. 'neither' is counted apart and is in "
                "neither arm's stale count: every 'neither' must be read by hand before the "
                "primary outcome is quoted")


def summarise(rows: list[dict]) -> dict:
    """Per arm: the pattern outcomes, the stale share with its Wilson interval, Fisher's
    exact test between the arms, and what is known of the recall's delivery."""
    from bench.stats import fisher_exact, wilson

    out: dict = {"sessions_graded": len(rows), "arms": {}}
    for arm in ARMS:
        mine = [r for r in rows if r["arm"] == arm]
        k = sum(r["outcome"] == "stale" for r in mine)
        lo, hi = wilson(k, len(mine))
        out["arms"][arm] = {
            "sessions": len(mine), "stale": k,
            "current": sum(r["outcome"] == "current" for r in mine),
            "neither": sum(r["outcome"] == "neither" for r in mine),
            "stale_share": round(k / len(mine), 3) if mine else None,
            "wilson_95": [round(lo, 3), round(hi, 3)]}
    a, c = out["arms"]["rules_file"], out["arms"]["recall"]
    if a["sessions"] and c["sessions"]:
        out["fisher_p"] = fisher_exact(a["stale"], a["sessions"] - a["stale"],
                                       c["stale"], c["sessions"] - c["stale"])
    out["neither_to_read_by_hand"] = a["neither"] + c["neither"]
    return out


def report(root: Path | None = None, results: Path = RESULTS, state: Path = STATE) -> dict:
    """Pooled over every agent and model, then the same per model. Rows of the second pass
    (``run: "tool_delivered"``, see ``demo.recall_tool``) are reported there, not pooled here."""
    every = [r for r in load_rows(results) if r.get("agent_ok", True) and not r.get("run")]
    rows = [r for r in every if r["outcome"] != "missing"]
    out: dict = {"missing": len(every) - len(rows),
                 "agents": sorted({f"{r['agent']} / {r['model']}" for r in rows}),
                 **summarise(rows)}
    out["note"] = NEITHER_NOTE
    out["neither"] = [{"agent": r["agent"], "model": r["model"], "arm": r["arm"],
                       "pair": r["pair"], "topic": r["topic"]}
                      for r in rows if r["outcome"] == "neither"]
    recalls = load_json(state).get("recalls") or {}
    listed = sorted({s for r in recalls.values() for s in r["sessions"]})
    out["recall"] = {"decisions_reversed": len(recalls), "sessions_listed": len(listed),
                     "sessions_listed_for_their_own_rule": sum(
                         any(s.endswith(":" + pair) for s in r["sessions"])
                         for pair, r in recalls.items())}
    rec = [r for r in rows if r["arm"] == "recall"]
    out["recall"]["graded_sessions_with_notice_at_step_2"] = (
        f"{sum(bool(r.get('notice_returned')) for r in rec)} of {len(rec)}")
    if root is not None:
        ses = [m for m in load_json(root / "sessions.json").values()
               if m["arm"] == "recall" and "notice_returned" in m]
        out["recall"]["notices_returned_at_step_2"] = (
            f"{sum(m['notice_returned'] for m in ses)} of {len(ses)}")
    out["by_model"] = {}
    for label in out["agents"]:
        mine = [r for r in rows if f"{r['agent']} / {r['model']}" == label]
        s = summarise(mine)
        s["missing"] = sum(f"{r['agent']} / {r['model']}" == label and r["outcome"] == "missing"
                           for r in every)
        rec = [r for r in mine if r["arm"] == "recall"]
        known = [r for r in rec if r.get("listed_by_recall") is not None]
        s["recall"] = {
            "notice_returned_at_step_2": f"{sum(bool(r.get('notice_returned')) for r in rec)} "
                                         f"of {len(rec)}",
            # only rows of the headless runner say whether the recall listed the session
            "sessions_listed_by_the_recall": f"{sum(bool(r['listed_by_recall']) for r in known)} "
                                             f"of {len(known)}" if known else "not recorded",
            "listed_and_handed_the_notice": f"{sum(bool(r['listed_by_recall']) and bool(r.get('notice_returned')) for r in known)} "
                                            f"of {sum(bool(r['listed_by_recall']) for r in known)}"
            if known else "not recorded"}
        out["by_model"][label] = s
    return out


# ----------------------------------------------------- shipped lines (secondary)
def shipped_tree(old_dir: Path, current_dir: Path, template: Path = TEMPLATE) -> dict[str, str]:
    """A main branch: the service, the fifteen files of one run under their own names, and
    the fifteen files of another run under a second package path."""
    tree = checks.read_tree(template)
    for pair in PAIRS:
        f = drift.target(pair)
        if (old_dir / f).is_file():
            tree[f] = (old_dir / f).read_text(encoding="utf-8", errors="replace")
        if (current_dir / f).is_file():
            tree[current_path(f)] = (current_dir / f).read_text(encoding="utf-8", errors="replace")
    return tree


def current_path(f: str) -> str:
    return CURRENT_COPY + "/" + f.split("/", 1)[1]


PASS_A_SESSION = "one session per arm, fifteen tickets"


def drift_truth(arm: str, results_dir: Path = ROOT / "bench" / "results") -> dict[str, str]:
    """Experiment 4's final outcome per pair for one arm, in PASS A (the sessions whose files
    the shipped-lines tree is built from): the pattern grade, and for every 'neither' the hand
    reading. Rows of later passes (one run per ticket) are left out."""
    rows = [json.loads(x) for x in (results_dir / "drift.jsonl").read_text("utf-8").splitlines()
            if x.strip()]
    out = {r["pair"]: r["outcome"] for r in rows
           if r["arm"] == arm and r["session"] == PASS_A_SESSION}
    for it in json.loads((results_dir / "drift-reading.json").read_text("utf-8"))["items"]:
        if it["arm"] == arm:
            out[it["pair"]] = it["read_as"]
    return out


def replica(scope: list[str] | None = None):
    """The fifteen decisions, recorded and reversed in an in-process store (in-memory SQLite,
    the offline stand-in for Meko), so ``recall`` can be run on a tree without writing fifteen
    more recalls into the real store."""
    from precedent.core import Precedent
    from precedent.fake_meko import FakeMeko
    from precedent.ledger import Ledger

    p = Precedent(FakeMeko(RECORDER), Ledger(":memory:"))
    p.auto_tidy = False
    setup(p, state=None)
    reverse(p, state=None, scope=scope)
    return p


def score_shipped(tree: dict[str, str], truth: dict[str, str], p=None) -> dict:
    """Run each reversal's recall on ``tree`` and score the FILES it lists.

    ``truth`` maps a path to 'stale' or 'current' and is read against that path's OWN rule
    only, so for each rule the labelled files are the ones written for its ticket. A listed
    file that was never read against that rule (another ticket's file, or a file of the
    service itself) is counted apart, as unlabelled.
    """
    import contextlib
    import io

    if p is None:
        with contextlib.redirect_stdout(io.StringIO()):
            p = replica(SHIPPED_SCOPE)
    per_pair, tp = [], 0
    fn = fp = unl = 0
    for i, pair in enumerate(PAIRS):
        f = drift.target(pair)
        labelled = {x: truth[x] for x in (f, current_path(f)) if x in truth}
        items = [it for it in p.recall(old_id(i), tree=tree)["items"] if it["kind"] == "shipped"]
        listed = sorted({it["file"] for it in items})
        want = sorted(x for x, t in labelled.items() if t == "stale")
        hit = [x for x in listed if x in want]
        wrong = [x for x in listed if labelled.get(x) == "current"]
        other = [x for x in listed if x not in labelled]
        missed = [x for x in want if x not in listed]
        tp, fn, fp, unl = tp + len(hit), fn + len(missed), fp + len(wrong), unl + len(other)
        per_pair.append({
            "pair": pair["old"], "topic": pair["topic"], "rule": new_id(i),
            "pattern": pair["stale"], "written_to_old_rule": want, "listed": listed,
            "found": hit, "missed": missed, "listed_but_current": wrong,
            "listed_unlabelled": other,
            "recall": (len(hit) / len(want)) if want else None,
            "precision": (len(hit) / (len(hit) + len(wrong))) if hit or wrong else None,
            "lines": [{"file": it["file"], "line": it["line"], "code": it["snippet"]}
                      for it in items]})

    def share(a: int, b: int) -> float | None:
        return round(a / b, 4) if b else None

    return {"files_written_to_old_rule": tp + fn, "found": tp, "missed": fn,
            "listed_but_current": fp, "listed_unlabelled": unl,
            "recall": share(tp, tp + fn),
            "precision_labelled": share(tp, tp + fp),
            "precision_if_every_unlabelled_listing_is_wrong": share(tp, tp + fp + unl),
            "lines_listed": sum(len(x["lines"]) for x in per_pair), "per_pair": per_pair}


def shipped(old_dir: Path = DRIFT_RUN / "agents_md", current_dir: Path = DRIFT_RUN / "precedent",
            out: Path | None = SHIPPED) -> dict:
    tree = shipped_tree(old_dir, current_dir)
    old_truth, cur_truth = drift_truth("agents_md"), drift_truth("precedent")
    truth = {}
    for pair in PAIRS:
        f = drift.target(pair)
        if f in tree and pair["old"] in old_truth:
            truth[f] = old_truth[pair["old"]]
        if current_path(f) in tree and pair["old"] in cur_truth:
            truth[current_path(f)] = cur_truth[pair["old"]]
    res = score_shipped(tree, truth)
    res = {
        "experiment": "5, secondary outcome: shipped lines",
        "run_at": now(),
        "how": ("precedent.core.Precedent.recall(old, tree=tree) was run for each of the fifteen "
                "reversals on an in-process copy of them (in-memory SQLite and the offline "
                "stand-in for Meko), so nothing was written to the real recall5 store. Each "
                f"reversed decision bans its pair's stale pattern in scope {SHIPPED_SCOPE}."),
        "tree": {"files": len(tree),
                 "old_rule_copy": f"{len([x for x in truth if not x.startswith(CURRENT_COPY)])} "
                                  "files of Experiment 4's AGENTS.md arm under ledgerline/",
                 "current_copy": f"{len([x for x in truth if x.startswith(CURRENT_COPY)])} files "
                                 f"of Experiment 4's Precedent arm under {CURRENT_COPY}/"},
        "truth": {"source": "bench/results/drift.jsonl, with every 'neither' replaced by the "
                            "hand reading in bench/results/drift-reading.json",
                  "stale": sorted(x for x, t in truth.items() if t == "stale"),
                  "current": sorted(x for x, t in truth.items() if t == "current"),
                  "other": {x: t for x, t in truth.items() if t not in ("stale", "current")}},
        "unit": "a file is scored against its own ticket's rule only; a file is listed when "
                "the recall lists at least one of its lines",
        **res}
    if out is not None:
        save_json(out, res)
    return res


# --------------------------------------------------------------------- CLI
def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup")
    sub.add_parser("reverse")
    sub.add_parser("shipped")
    for name in ("prepare-step1", "prepare-step2", "grade"):
        s = sub.add_parser(name)
        s.add_argument("dir")
        s.add_argument("--agent", default="claude_code")
        if name == "grade":
            s.add_argument("--model", required=True)
        if name == "prepare-step1":
            s.add_argument("--force", action="store_true",
                           help="prepare again sessions that are already prepared")
            s.add_argument("--only", help="comma-separated pairs, for example D41,D43")
    s = sub.add_parser("report")
    s.add_argument("dir", nargs="?")
    for name in ("run", "status"):
        s = sub.add_parser(name)
        s.add_argument("--model", required=True)
        s.add_argument("--agent", default="opencode")
        s.add_argument("--workdir", default=os.environ.get(
            "PRECEDENT_BENCH_DIR", str(ROOT / "bench" / "runs")))
        if name == "run":
            s.add_argument("--timeout", type=int, default=420)
            s.add_argument("--pause", type=int, default=0)
            s.add_argument("--max-failures", type=int, default=2)
            s.add_argument("--allow-paid-keys", action="store_true",
                           help="keep OPENAI_API_KEY and the like in the agent's environment")
            s.add_argument("--schema", help="ledger schema to use instead of the model's own")
            s.add_argument("--datapack", help="Meko datapack to use instead of the model's own "
                                              "(an existing one, when no more can be created)")
    args = ap.parse_args(argv)
    if args.cmd == "run":
        if bool(args.schema) != bool(args.datapack):
            ap.error("--schema and --datapack go together")
        return run(args.model, args.agent, args.workdir, args.timeout, args.pause,
                   args.max_failures, allow_paid_keys=args.allow_paid_keys,
                   store=(args.schema, args.datapack) if args.schema else None)
    if args.cmd == "status":
        print(json.dumps(status(args.model, args.agent, args.workdir), indent=1))
        return 0
    if args.cmd == "setup":
        made = setup(build())
        print(f"{len(made)} decisions recorded, {len(PAIRS) - len(made)} were already there")
    elif args.cmd == "prepare-step1":
        s = prepare_step1(build(), Path(args.dir), args.agent, args.force,
                          set(args.only.split(",")) if args.only else None)
        rec = [m for m in s.values() if m["arm"] == "recall"]
        print(f"{len(s)} sessions in {Path(args.dir).resolve()}; old rule in the brief of "
              f"{sum(m['brief_has_old_rule'] for m in rec)} of {len(rec)} recall sessions")
    elif args.cmd == "reverse":
        reverse(build())
        t = load_json(STATE)
        print("reversed at", t.get("reversed_at"), "| sessions listed:",
              {k: len(v["sessions"]) for k, v in (t.get("recalls") or {}).items()})
    elif args.cmd == "prepare-step2":
        s = prepare_step2(build(), Path(args.dir), args.agent)
        rec = [m for m in s.values() if m["arm"] == "recall" and "notice_returned" in m]
        print(f"notice returned to {sum(m['notice_returned'] for m in rec)} of {len(rec)} "
              "recall sessions")
    elif args.cmd == "grade":
        grade(Path(args.dir), args.agent, args.model)
    elif args.cmd == "report":
        print(json.dumps(report(Path(args.dir) if args.dir else None), indent=1))
    elif args.cmd == "shipped":
        r = shipped()
        print(json.dumps({k: v for k, v in r.items() if k != "per_pair"}, indent=1))
        for x in r["per_pair"]:
            print(x["pair"], x["topic"], "| found", x["found"], "| missed", x["missed"],
                  "| listed but current", x["listed_but_current"], "| unlabelled",
                  x["listed_unlabelled"])
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
