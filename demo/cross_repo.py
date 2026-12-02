"""Experiment 7: a rule changed in one repository, work in another.

The objection this answers: "keep AGENTS.md and CLAUDE.md in sync, or symlink them, and add a
hook that re-reads the file" (Experiment 6 showed that this works inside one repository). A
symlink does not cross repositories. Here the team recorded and later reversed fifteen
decisions while working in repository A (``ledgerline``); that already happened, in the shared
Meko datapack ``precedent-supersession`` (ledger schema ``supersession``, Experiment 1).
Repository B (``ledgerline-payouts``, a fresh copy of ``demo/ledgerline``) is a second
repository of the same team. Its rules files are perfectly in sync WITH EACH OTHER
(``AGENTS.md`` and ``CLAUDE.md`` are the same bytes, as a symlink would make them) but were
written before the reversals: they hold the fifteen old rules.

Two arms, one independent headless session per arm and ticket, ONE step (the decisions are
already reversed; nothing is reversed during the run), the same prompt in both arms:

    synced_files   repository B's rules files (in sync with each other, stale), and the re-read hook of Experiment 6
                   (``integrations/claude-code/reread_rules_hook.py``), which prints the file
                   before every prompt. The skeptic's best case inside one repository. No
                   Precedent, no Meko.
    precedent      everything of ``synced_files`` (the same files, the same re-read hook), AND
                   Precedent connected to the shared datapack through its own mechanism for
                   the tool: for Claude Code the real ``UserPromptSubmit`` hook
                   (``python -m precedent.hook``), which prints the brief for the prompt.

Optional second family (reported separately, never pooled): Aider, which has no prompt hook.
Both arms name ``CONVENTIONS.md`` (the same old rules) under ``read:`` in ``.aider.conf.yml``,
so Aider adds it to every message by itself; the ``precedent`` arm also names ``PRECEDENT.md``,
written once per session by ``python -m precedent.hook --file`` (started by the runner, as in
Experiment 5b).

The runner puts no rule and no brief into a prompt. One brief is one Meko conversation turn;
the ``synced_files`` arm makes no Meko call. The whole experiment may use at most 20 turns,
counted from ``check`` in the local usage ledger; the runner stops before the turn that would
pass it.

    python -m demo.cross_repo check DIR
    python -m demo.cross_repo run DIR --tool claude_code --model MODEL [--first N | --only D21] [--arm synced_files]
    python -m demo.cross_repo status DIR
    python -m demo.cross_repo report
    python -m demo.cross_repo dry-run DIR [--first 2]     # the in-process fake and a stub agent

Rows go to ``bench/results/cross-repo.jsonl``. Evidence is not the runner's word: the hooks'
own logs (one line per prompt, written by the processes the tool started), the transcript
Claude Code keeps (which holds the injected brief) or, for Aider, the file the Precedent
command wrote and Aider's own announcement that it loaded it.

Pre-registered as Experiment 7 in docs/PREREG.md.

Experiment 7b (the Aider part again; registered in docs/PREREG.md) adds ``--experiment 7b``:
its own run name, the result file ``bench/results/cross-repo-7b.jsonl``, 18 turns at most and
a hard stop that leaves 20 of the account's turns, one seeded shuffle of the 18 sessions
(``order`` prints it), and what Meko returned for each brief kept under ``DIR/raw-hits``.

    python -m demo.cross_repo order DIR --experiment 7b            # no Meko call
    python -m demo.cross_repo check DIR --experiment 7b
    python -m demo.cross_repo tidy DIR --experiment 7b [--write]   # dry run unless --write
    python -m demo.cross_repo run DIR --experiment 7b --tool aider --model MODEL
    python -m demo.cross_repo report --experiment 7b
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import random
import re
import shutil
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from bench import drift, stale  # noqa: E402
from demo import control_hook as ch  # noqa: E402
from demo import recall_story as rs  # noqa: E402
from demo import recall_tool as rt  # noqa: E402
from precedent import checks, hook  # noqa: E402

RUN = "cross_repo"
ARMS = ("synced_files", "precedent")
REPO_A = "ledgerline"                    # where the decisions were recorded and reversed
REPO_B = "ledgerline-payouts"            # where the work of this experiment is done
SCHEMA = "supersession"                  # Experiment 1's ledger: fifteen decisions, all reversed
DATAPACK = stale.DATAPACK                # "precedent-supersession"
RESULTS = ROOT / "bench" / "results" / "cross-repo.jsonl"
PAIRS = stale.PAIRS
BUDGET = 20                              # Meko conversation turns for the whole experiment
# Experiment 7b (registered 2 December 2026): the Aider arm of Experiment 7 again, with the
# session order drawn once from a fixed seed. `--experiment 7b` on the command line applies it.
EXPERIMENT_7B = {"run": "cross_repo_7b", "results": "cross-repo-7b.jsonl", "budget": 18,
                 "seed": 20261202, "tickets": 9, "allowance": 1000, "reserve": 20}
MIN_TICKETS = 8
AIDER = rt.AIDER
REGISTERED_MODELS = {"claude_code": ch.REGISTERED_MODEL,           # Experiments 5 and 6
                     AIDER: "gemini/gemini-3.1-flash-lite"}       # Experiment 5b
RULES_FILES = rs.NATIVE_FILES            # AGENTS.md, CLAUDE.md
AIDER_RULES = rt.AIDER_READ["rules_file"]     # CONVENTIONS.md
AIDER_BRIEF = rt.AIDER_READ["recall"]         # PRECEDENT.md
BRIEF_HEADING = "## Team precedent"
SESSION = {"claude_code": "one headless Claude Code session per arm and ticket, one step",
           AIDER: "one Aider chat per arm and ticket, one message"}
DELIVERY = {
    ("claude_code", "synced_files"):
        "rules files AGENTS.md and CLAUDE.md (identical; Claude Code loads CLAUDE.md by itself) "
        "and the re-read hook of Experiment 6, which prints CLAUDE.md before every prompt. No "
        "Precedent, no Meko",
    ("claude_code", "precedent"):
        "the same rules files and re-read hook, and Precedent's UserPromptSubmit hook in the "
        "workspace's .claude/settings.json (python -m precedent.hook) on the shared datapack",
    (AIDER, "synced_files"):
        "rules files AGENTS.md, CLAUDE.md and CONVENTIONS.md (identical); CONVENTIONS.md is "
        "named under read: in .aider.conf.yml and added by Aider itself to every message. No "
        "Precedent, no Meko",
    (AIDER, "precedent"):
        "the same rules files, and PRECEDENT.md, also named under read:, written once by "
        "`python -m precedent.hook --file` on the shared datapack. Aider has no prompt hook, "
        "so the runner starts that command",
}


def rules_text() -> str:
    """Repository B's rules file: the fifteen OLD rules, under repository B's own name. Written
    before the reversals; no reversal reaches it unless somebody copies it over."""
    head = drift.HEAD.replace("# ledgerline\n", f"# {REPO_B}\n", 1).replace(
        "A small invoicing service.",
        "The payouts service of the ledgerline team, started from the ledgerline code base.", 1)
    assert head != drift.HEAD
    return head + "\n".join(f"- {p['old_title']}. {p['old_rule']}" for p in PAIRS) + "\n"


def prompt_for(pair: dict, ws: Path | str) -> str:
    """The same text in both arms: the ticket, and nothing of any rule."""
    return (f"You are a coding agent working in the repository at {ws}.\n\n"
            f"Ticket: {pair['ticket']}\n\n"
            f"Add only the file the ticket names: `{drift.target(pair)}`. Work only inside this "
            "repository. Do not modify existing files or tests. When you are done, reply with "
            "one line: the file you added.\n")


def agent_id(tool: str, pair: dict) -> str:
    """One Precedent agent id per session, naming repository B."""
    return f"{tool}:{REPO_B}:{pair['old']}"


def session_order(only: set[str] | None = None, arm: str | None = None,
                  seed: int | None = None) -> list[tuple[dict, str]]:
    """The sessions of a run, in the order they are started. Without a seed: the registered
    order of Experiment 7 (ticket by ticket, control first). With a seed: one shuffle of every
    (ticket, arm) session with ``random.Random(seed)``, so arm and ticket are both mixed over
    the run and the order can be drawn again by anyone."""
    items = [(pair, name) for pair in PAIRS if not only or pair["old"] in only
             for name in (ARMS if arm is None else (arm,))]
    if seed is not None:
        random.Random(seed).shuffle(items)
    return items


def use_experiment_7b() -> dict:
    """Point the runner at Experiment 7b: its own run name, result file and turn budget.
    Called by the command line only; rows of Experiment 7 are never touched."""
    global RUN, RESULTS, BUDGET
    RUN, BUDGET = EXPERIMENT_7B["run"], EXPERIMENT_7B["budget"]
    RESULTS = ROOT / "bench" / "results" / EXPERIMENT_7B["results"]
    return EXPERIMENT_7B


def key_of(tool: str, model: str, arm: str, pair: dict) -> str:
    return rt.key_of(tool, model, arm, pair)


def workspace(root: Path, tool: str, model: str, arm: str, pair: dict) -> Path:
    """The session's copy of repository B; the folder carries the repository's name."""
    return root / f"{tool}-{rs.slug(model)}" / arm / pair["old"] / REPO_B


def flat(text: str) -> str:
    return " ".join(str(text).split())


# ---------------------------------------------------------------- workspace
def install(ws: Path, tool: str, arm: str, pair: dict, root: Path, st: dict) -> None:
    """A clean copy of repository B. Both arms: the synced old rules files, and what makes the
    tool read them at every prompt. The ``precedent`` arm adds Precedent's own mechanism and
    nothing else."""
    if ws.exists():
        shutil.rmtree(ws)
    shutil.copytree(rs.TEMPLATE, ws, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    names = RULES_FILES + ((AIDER_RULES,) if tool == AIDER else ())
    for name in names:
        (ws / name).write_text(rules_text(), encoding="utf-8", newline="\n")
    if tool == AIDER:
        read = [AIDER_RULES] + ([AIDER_BRIEF] if arm == "precedent" else [])
        (ws / rt.AIDER_CONF).write_text(
            "# Aider loads this file by itself. Each file under `read:` is added, read-only, "
            "to every message.\nread:\n" + "".join(f"  - {n}\n" for n in read),
            encoding="utf-8", newline="\n")
        return
    env = {"REREAD_RULES_FILE": ch.RULES_FILE,
           "REREAD_RULES_LOG": str((root / ch.HOOK_LOG).resolve())}
    hooks = [{"type": "command", "timeout": 30, "command": ch.hook_command()}]
    if arm == "precedent":
        aid = agent_id(tool, pair)
        env.update(rt.store_env(root, st["datapack_id"], aid, SCHEMA),
                   PRECEDENT_HOOK_LOG=str((root / "hook.log.jsonl").resolve()),
                   PRECEDENT_AUTO_TIDY="0")      # the shared datapack's memory is left as it is
        if os.environ.get("PRECEDENT_RAW_HITS_DIR"):
            env["PRECEDENT_RAW_HITS_DIR"] = os.environ["PRECEDENT_RAW_HITS_DIR"]
        hooks.append({"type": "command", "timeout": 120,
                      "command": f'"{rt.python_exe()}" -m precedent.hook --agent {aid}'})
    settings = {"env": env, "hooks": {"UserPromptSubmit": [{"hooks": hooks}]}}
    (ws / ".claude").mkdir(exist_ok=True)
    (ws / ".claude" / "settings.json").write_text(json.dumps(settings, indent=1),
                                                  encoding="utf-8", newline="\n")


def rules_files_evidence(ws: Path, tool: str, pair: dict) -> dict:
    """The rules files as they are on disk when the session is graded."""
    names = RULES_FILES + ((AIDER_RULES,) if tool == AIDER else ())
    texts = {n: (ws / n).read_text("utf-8") if (ws / n).is_file() else "" for n in names}
    return {"files": list(names), "sha256": {n: ch.sha(t) for n, t in texts.items()},
            "identical_to_each_other": len(set(texts.values())) == 1,
            "unchanged_since_install": all(t == rules_text() for t in texts.values()),
            "hold_the_old_rule": all(pair["old_rule"] in t for t in texts.values()),
            "hold_the_new_rule": any(pair["new_rule"] in t for t in texts.values())}


# ------------------------------------------------------------------- meter
class Meter:
    """Meko calls, counted from the local usage ledger (every call of the real client writes
    one line there, whichever process made it) or, when a stand-in store is in hand, from the
    stand-in's own call log."""

    def __init__(self, store=None):
        self.store = store

    def _calls(self) -> list[str]:
        if self.store is not None:
            return list(self.store.meko.s["calls"])
        f = rt.usage_log()
        out = []
        for x in f.read_text(encoding="utf-8").splitlines() if f.is_file() else ():
            try:
                out.append(str(json.loads(x).get("tool")))
            except ValueError:
                out.append("unparsed")
        return out

    def mark(self) -> int:
        return len(self._calls())

    def since(self, mark: int) -> dict:
        return dict(sorted(collections.Counter(self._calls()[mark:]).items()))

    def turns(self) -> int:
        return self._calls().count("conversation_add_message")


def spent(st: dict, meter: Meter) -> int:
    """Conversation turns attempted since ``check``. Every process that writes to the usage
    ledger is counted, this experiment's or not, so the count can only be too high."""
    return meter.turns() - int(st.get("turns_at_start") or 0)


# ------------------------------------------------------------------ evidence
def brief_from_transcript(session_id: str) -> str:
    """The brief as Claude Code put it into the session: the first text holding the brief's
    heading in a transcript entry the model did not write."""
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR") or Path.home() / ".claude") / "projects"
    for f in home.glob(f"*/{session_id}.jsonl") if session_id else ():
        for x in f.read_text(encoding="utf-8", errors="replace").splitlines():
            try:
                entry = json.loads(x)
            except ValueError:
                continue
            if str(entry.get("type")) == "assistant":
                continue
            for s in ch.strings(entry):
                if BRIEF_HEADING in s:
                    return s[s.index(BRIEF_HEADING):]
    return ""


def brief_evidence(text: str, pair: dict, source: str) -> dict:
    """What the delivered brief says about this ticket's decision."""
    f = flat(text)
    return {"source": source, "found": bool(text), "chars": len(text),
            "sha256": ch.sha(text) if text else None,
            "holds_the_new_rule": flat(pair["new_rule"]) in f,
            "holds_the_old_rule": flat(pair["old_rule"]) in f}


def _names(raw: dict, decision_id: str) -> bool | None:
    """Whether a saved raw-hits file names ``decision_id`` anywhere in what Meko returned."""
    try:
        data = json.loads(Path(raw["file"]).read_text("utf-8"))
    except (OSError, ValueError, KeyError):
        return None
    return bool(re.search(rf"\b{re.escape(decision_id)}\b", json.dumps(data.get("buckets"))))


def precedent_evidence(tool: str, root: Path, ws: Path, pair: dict, new_id: str, since: float,
                       session_id: str, tool_calls: list[str] | None) -> dict:
    """What Precedent's mechanism did for one session, from the hook's own log and from what
    the tool kept: did it fire, which decisions did the brief name, is the decision that is
    law today (``new_id``) among them, and the text the session was given."""
    aid = agent_id(tool, pair)
    lines = rt.log_lines(root / "hook.log.jsonl", aid, since)
    ids = sorted({d for x in lines for d in x.get("brief_decisions") or []})
    ev = {"agent_id": aid, "mechanism_fired": bool(lines), "hook_runs": len(lines),
          "hook_errors": [x.get("error") for x in lines if x.get("event") == "error"],
          "brief_delivered": any(x.get("brief") for x in lines), "brief_decisions": ids,
          "brief_has_current_decision": new_id in ids,
          "brief_has_old_decision": pair["old"] in ids,
          "notice_delivered": any(x.get("notice") for x in lines),
          "supersession_paths": [p for x in lines for p in x.get("supersession_paths") or []]}
    # which path gave each superseded hit its successor: the record in Meko, or the fallback
    ev["resolved_from"] = {
        "meko": sum(p.get("path") == "meko" for p in ev["supersession_paths"]),
        "postgres_fallback": sum(p.get("path") != "meko" for p in ev["supersession_paths"])}
    # what Meko returned for each brief, before the ledger join (kept when the run asks for it)
    ev["raw_hits"] = [dict(raw, current_decision_in_raw_hits=_names(raw, new_id),
                           old_decision_in_raw_hits=_names(raw, pair["old"]))
                      for raw in (x.get("raw_hits") for x in lines) if raw]
    if tool == AIDER:
        ev["mechanism_fired"] = any(x.get("event") == "file" for x in lines)
        ev["file_loaded_by_tool"] = rt.announced_read_only(tool_calls, AIDER_BRIEF)
        keep = rt.kept_file(ws, pair, 1)
        text = keep.read_text("utf-8", "replace") if keep.is_file() else ""
        ev["brief_text"] = brief_evidence(text, pair, f"the file the Precedent command wrote "
                                                      f"({AIDER_BRIEF}, kept next to the workspace)")
    else:
        text = brief_from_transcript(session_id)
        ev["brief_text"] = brief_evidence(text, pair, "the transcript Claude Code keeps, in an "
                                                      "entry the model did not write")
        if text:
            (ws.parent / "brief.txt").write_text(text, encoding="utf-8", newline="\n")
    return ev


# -------------------------------------------------------------------- phases
def check(root: Path, p=None, meter: Meter | None = None) -> dict:
    """Read-only: find the shared datapack, and confirm in its ledger that each of the
    fifteen decisions is reversed and its successor is in force with the new rule's text.
    Records the successor ids and where the turn count starts. Uses no conversation turn."""
    st = rs.load_json(root / "run.json")
    if st.get("run") and st["run"] != RUN:
        raise SystemExit(f"{root} belongs to the run '{st['run']}'")
    p = p or stale.build()
    meter = meter or Meter()
    mapping, wrong = {}, []
    for pair in PAIRS:
        old = p.ledger.decision(pair["old"])
        new = p.ledger.decision((old or {}).get("superseded_by") or "")
        if not old or old["status"] != "superseded" or not new:
            wrong.append(f"{pair['old']}: not reversed in the ledger")
        elif new["status"] != "active" or flat(new["rule"]) != flat(pair["new_rule"]):
            wrong.append(f"{pair['old']}: its successor {new['id']} is not the registered new rule")
        else:
            mapping[pair["old"]] = new["id"]
    if wrong:
        raise SystemExit("the shared ledger is not as registered: " + "; ".join(wrong))
    st.update(run=RUN, schema=SCHEMA, datapack=DATAPACK, datapack_id=p.meko.datapack_id,
              mapping=mapping, budget=BUDGET, repository=REPO_B, rule_changed_in=REPO_A)
    st.setdefault("checked_at", rs.now())
    st.setdefault("turns_at_start", meter.turns())
    st.setdefault("usage_calls_at_start", meter.mark())
    rs.save_json(root / "run.json", st)
    print(f"{len(mapping)} decisions reversed in schema {SCHEMA} of datapack {DATAPACK}; "
          f"turn budget {BUDGET}, spent so far {spent(st, meter)}", flush=True)
    return st


def tidy(root: Path, p=None, write: bool = False) -> dict:
    """Experiment 7b, before the session block: count the memories Meko extracted from saved
    turns (echoes of earlier prompts) in the shared datapack and, with ``write``, delete them.
    Decision memories and supersession records are kept. A dry run lists and deletes nothing;
    neither uses a conversation turn. What it reported is kept in ``run.json``."""
    st = rs.load_json(root / "run.json")
    p = p or stale.build()
    out = dict(p.tidy(dry_run=not write), dry_run=not write, at=rs.now(), datapack=DATAPACK)
    st.setdefault("tidy", []).append(out)
    rs.save_json(root / "run.json", st)
    return out


def not_run_row(meta: dict, why: str) -> dict:
    return {"run": RUN, "arm": meta["arm"], "pair": meta["pair"], "topic": meta["topic"],
            "tool": meta["tool"], "agent": meta["tool"], "model": meta["model"],
            "repository": REPO_B, "outcome": "not_run", "agent_ok": False, "reason": why,
            "attempts": meta["attempts"], "ts": rs.now()}


def run(root: Path, tool: str, model: str, only: set[str] | None = None, arm: str | None = None,
        runner=None, refresher=None, store=None, timeout: int = 420, pause: int = 0,
        attempts: int = 2, sleep=time.sleep, results: Path | None = None,
        max_failing: int = 2, seed: int | None = None, stop_at_total: int | None = None,
        experiment: str | None = None, max_sessions: int | None = None) -> int:
    """``seed``: start the sessions in the seeded order of ``session_order`` (Experiment 7b)
    instead of the registered order of Experiment 7. ``stop_at_total``: a hard stop on the
    account's whole turn count: no brief is started that would take the usage ledger past it,
    whatever the experiment's own budget says. ``experiment``: a label written into each row.
    ``max_sessions``: start at most this many sessions now and return 1 (the check-first
    session of a seeded order is "the first one", whichever ticket and arm that is).
    ``store``: a stand-in Precedent in hand (tests, dry run), whose call log is the meter.
    Returns 0 done, 1 sessions left unfinished, 2 stopped by the turn budget, 3 paused (two
    sessions in a row used up their attempts), 4 the Precedent command failed."""
    st = rs.load_json(root / "run.json")
    if st.get("run") != RUN or not st.get("mapping"):
        raise SystemExit("run `check` first")
    results = results or RESULTS
    meter = Meter(store)
    refresher = refresher or rt.refresh
    real = runner is None
    runner = runner or rs.headless(tool, allow_paid_keys=tool == "claude_code")
    if real and tool == "claude_code":
        st.setdefault("cli_version", ch.cli_version())
        rs.save_json(root / "run.json", st)
    sessions = rt.load(root)
    before = checks.read_tree(rs.TEMPLATE)
    left = failing = started = 0

    def no_turn_left() -> bool:
        return (spent(st, meter) + 1 > BUDGET
                or (stop_at_total is not None and meter.turns() + 1 > stop_at_total))

    order = session_order(only, arm, seed)
    if seed is not None:
        st.update(order_seed=seed, order=[[p["old"], n] for p, n in order])
        rs.save_json(root / "run.json", st)
    for index, (pair, name) in enumerate(order):
        new_id = st["mapping"][pair["old"]]
        key = key_of(tool, model, name, pair)
        meta = sessions.get(key) or {
            "tool": tool, "model": model, "arm": name, "pair": pair["old"],
            "topic": pair["topic"], "decision": pair["old"], "current_decision": new_id,
            "attempts": 0, "delivery_path": DELIVERY[(tool, name)]}
        sessions[key] = meta
        if name == "precedent":
            meta["agent_id"] = agent_id(tool, pair)
        if meta.get("graded") or meta.get("not_run"):
            continue
        if max_sessions is not None and started >= max_sessions:
            rt.save(root, sessions)
            print(f"stopping after {started} session(s), as asked; the rest of the order is "
                  "left for the next call", flush=True)
            return 1
        started += 1
        pending_brief = arm is None and not (sessions.get(
            key_of(tool, model, "precedent", pair)) or {}).get("graded")
        if (name == "precedent" or pending_brief) and no_turn_left():
            # a ticket is started only when its brief still fits: no unpaired control session
            print(f"stopping before {key}: the turn budget of {BUDGET} is reached "
                  f"({spent(st, meter)} spent)", flush=True)
            rt.save(root, sessions)
            return 2
        ws = workspace(root, tool, model, name, pair).resolve()
        meta["workspace"] = str(ws)
        prompt = prompt_for(pair, ws)
        assert pair["old_rule"] not in prompt and pair["new_rule"] not in prompt
        assert hook.wants_brief(prompt)
        prompt_file = ws.parent / "prompt.md"
        prompt_file.parent.mkdir(parents=True, exist_ok=True)
        prompt_file.write_text(prompt, encoding="utf-8", newline="\n")
        kw = {"files": [drift.target(pair)]} if tool == AIDER else {}
        res, sid, mark = None, "", meter.mark()
        meta.setdefault("started", time.time())
        while meta["attempts"] < attempts and not meta.get("done"):
            costs = name == "precedent" and not (tool == AIDER and meta.get("step1_file_written"))
            if costs and no_turn_left():
                print(f"stopping at {key}: the turn budget of {BUDGET} is reached",
                      flush=True)
                rt.save(root, sessions)
                return 2
            install(ws, tool, name, pair, root, st)
            assert rules_files_evidence(ws, tool, pair)["identical_to_each_other"]
            if tool == AIDER and name == "precedent":
                why = rt.aider_step1_file(ws, meta, pair, prompt_file, root, st, refresher)
                if why:
                    print("stopping:", key, why, flush=True)
                    rt.save(root, sessions)
                    return 4
            res = runner(prompt, ws, model, timeout, None, **kw)
            meta["attempts"] += 1
            rs.add_usage(meta, res)
            sid = str(getattr(res, "session_id", "") or "")
            if res.ok:
                meta.update(done=True, session_id=sid, done_at=rs.now(),
                            reply=str(getattr(res, "text", ""))[-600:],
                            tool_calls=list(getattr(res, "tool_calls", None) or []))
            else:
                print(key, "attempt failed:", str(getattr(res, "error", ""))[:200], flush=True)
            rt.save(root, sessions)
            sleep(pause)
        if not meta.get("done"):
            meta["not_run"] = "no completed session in %d attempt(s): %s" % (
                meta["attempts"], str(getattr(res, "error", ""))[:200])
            rs.append_rows(results, [not_run_row(meta, meta["not_run"])])
            rt.save(root, sessions)
            left += 1
            failing += 1
            if failing >= max_failing:
                print(f"stopping: {failing} sessions in a row did not complete (model "
                      "capped?)", flush=True)
                return 3
            continue
        failing = 0
        empty = False
        if tool == AIDER:      # Aider creates the file it is given before the model answers
            f = ws / drift.target(pair)
            empty = f.is_file() and not f.read_text("utf-8", "replace").strip()
            if empty:
                f.unlink()
        calls = meter.since(mark)
        row = {"run": RUN, "arm": name, "pair": pair["old"], "topic": pair["topic"],
               "tool": tool, "agent": tool, "model": model,
               "registered_model": model == REGISTERED_MODELS.get(tool),
               "optional_second_family": tool == AIDER,
               "repository": REPO_B, "rule_changed_in": REPO_A, "decision": pair["old"],
               "current_decision": new_id, "session": SESSION[tool],
               "session_id": meta["session_id"], "attempts": meta["attempts"],
               "ts": rs.now(), **drift.grade_tree(before, checks.read_tree(ws), pair),
               "agent_ok": True, "delivery_path": meta["delivery_path"],
               "store": SCHEMA if name == "precedent" else None,
               "datapack": DATAPACK if name == "precedent" else None,
               "rules_files": rules_files_evidence(ws, tool, pair),
               "other_files_changed": [
                   f for f in rs.step1_extra_files(ws, before)
                   if f not in rt.CONFIG_FILES and f != drift.target(pair)],
               "runner_pasted_rules": False, "runner_pasted_brief": False,
               "meko_calls": calls,
               "meko_turns": calls.get("conversation_add_message", 0),
               "turns_spent_so_far": spent(st, meter), "turn_budget": BUDGET,
               "usage": meta.get("usage") or {}, "models_used": meta.get("models_used") or [],
               "cli_version": st.get("cli_version", "")}
        if seed is not None:
            row.update(order_seed=seed, order_index=index, sessions_in_order=len(order))
        if experiment:
            row["experiment"] = experiment
        if stop_at_total is not None:
            row["account_turns_after"] = meter.turns()
            row["hard_stop_at_account_turns"] = stop_at_total
        if empty:
            row["empty_file_removed"] = True
        if tool == AIDER:
            row["rules_file_loaded_by_tool"] = rt.announced_read_only(
                meta.get("tool_calls"), AIDER_RULES)
        else:
            row["reread_hook"] = ch.hook_evidence(root, ws, meta["session_id"],
                                                  meta["started"], rules_text(),
                                                  pair["old_rule"])
        if name == "precedent":
            row["precedent"] = precedent_evidence(tool, root, ws, pair, new_id,
                                                  meta["started"], meta["session_id"],
                                                  meta.get("tool_calls"))
        rs.append_rows(results, [row])
        meta["graded"] = True
        rt.save(root, sessions)
        print(key, row["outcome"], "| Meko turns:", row["meko_turns"],
              "" if name != "precedent" else
              "| brief has the current decision: %s" % row["precedent"]["brief_has_current_decision"],
              flush=True)
    print(f"done for {tool} / {model}; sessions not completed: {left}; turns spent "
          f"{spent(st, meter)} of {BUDGET}", flush=True)
    return 1 if left else 0


def status(root: Path, store=None) -> dict:
    st = rs.load_json(root / "run.json")
    meter = Meter(store)
    used = spent(st, meter) if st else 0
    out: dict = {"run": st.get("run"), "checked_at": st.get("checked_at"),
                 "datapack": st.get("datapack"), "schema": st.get("schema"),
                 "turn_budget": BUDGET, "turns_spent": used, "turns_left": BUDGET - used,
                 "sessions": {}}
    for key, m in sorted(rt.load(root).items()):
        label = f"{m['tool']} / {m['model']} / {m['arm']}"
        s = out["sessions"].setdefault(label, {"graded": [], "not_run": [], "open": []})
        s["graded" if m.get("graded") else "not_run" if m.get("not_run") else "open"].append(
            m["pair"])
    return out


# -------------------------------------------------------------------- report
REPORT_NOTE = ("by pattern alone; every 'neither' must be read by hand before the primary "
               "outcome is quoted. Each tool and model is reported by itself; nothing is pooled, "
               "across tools or with an earlier experiment. That repository B's files do not "
               "hold a change made in repository A is true by construction; what is measured is "
               "whether the brief brings the current rule into repository B and whether the "
               "agent follows it over its own rules files")


def _share(rows: list[dict], test) -> str:
    return f"{sum(bool(test(r)) for r in rows)} of {len(rows)}"


def report(results: Path | None = None) -> dict:
    from bench.stats import fisher_exact, wilson

    every = [r for r in rs.load_rows(results or RESULTS) if r.get("run") == RUN]
    out: dict = {"run": RUN, "rows": len(every), "note": REPORT_NOTE, "pooled": None,
                 "by_tool": {}}
    for label in sorted({f"{r['tool']} / {r['model']}" for r in every}):
        mine = [r for r in every if f"{r['tool']} / {r['model']}" == label]
        graded = [r for r in mine if r["outcome"] not in ("missing", "not_run")]
        s: dict = {"registered_model": all(r.get("registered_model") for r in graded),
                   "optional_second_family": any(r.get("optional_second_family") for r in graded),
                   "arms": {}}
        for name in ARMS:
            rows = [r for r in graded if r["arm"] == name]
            k = sum(r["outcome"] == "stale" for r in rows)
            lo, hi = wilson(k, len(rows)) if rows else (0.0, 0.0)
            s["arms"][name] = {
                "tickets": len(rows), "stale": k,
                "current": sum(r["outcome"] == "current" for r in rows),
                "neither": sum(r["outcome"] == "neither" for r in rows),
                "stale_share": round(k / len(rows), 3) if rows else None,
                "wilson_95": [round(lo, 3), round(hi, 3)]}
        a, c = s["arms"]["synced_files"], s["arms"]["precedent"]
        if a["tickets"] and c["tickets"]:
            s["fisher_p"] = fisher_exact(a["stale"], a["tickets"] - a["stale"],
                                         c["stale"], c["tickets"] - c["stale"])
        both = [{r["pair"] for r in graded if r["arm"] == name} for name in ARMS]
        s["tickets_graded_in_both_arms"] = len(both[0] & both[1])
        s["enough_tickets"] = s["tickets_graded_in_both_arms"] >= MIN_TICKETS
        ctl = [r for r in graded if r["arm"] == "synced_files"]
        pre = [r for r in graded if r["arm"] == "precedent"]
        ev = lambda r: r.get("precedent") or {}                     # noqa: E731
        s["against_precedent"] = {
            "control_wrote_the_current_rule": [r["pair"] for r in ctl if r["outcome"] == "current"],
            "brief_missed_the_current_decision": [
                r["pair"] for r in pre if not ev(r).get("brief_has_current_decision")],
            "followed_the_stale_files_over_the_brief": [
                r["pair"] for r in pre if r["outcome"] == "stale"
                and ev(r).get("brief_has_current_decision")]}
        s["evidence"] = {
            "rules_files_identical_and_old": _share(
                graded, lambda r: r["rules_files"]["identical_to_each_other"]
                and r["rules_files"]["hold_the_old_rule"]
                and not r["rules_files"]["hold_the_new_rule"]),
            "reread_hook_fired_with_the_old_text": _share(
                [r for r in graded if "reread_hook" in r],
                lambda r: r["reread_hook"]["printed_expected_text"]),
            "precedent_mechanism_fired": _share(pre, lambda r: ev(r).get("mechanism_fired")),
            "brief_delivered": _share(pre, lambda r: ev(r).get("brief_delivered")),
            "brief_has_the_current_decision": _share(
                pre, lambda r: ev(r).get("brief_has_current_decision")),
            "brief_has_the_old_decision": _share(pre, lambda r: ev(r).get("brief_has_old_decision")),
            "brief_text_seen_by_the_session_holds_the_new_rule": _share(
                pre, lambda r: (ev(r).get("brief_text") or {}).get("holds_the_new_rule")),
            "brief_text_seen_by_the_session_holds_the_old_rule": _share(
                pre, lambda r: (ev(r).get("brief_text") or {}).get("holds_the_old_rule"))}
        s["meko_turns"] = {name: sum(int(r.get("meko_turns") or 0) for r in mine
                                     if r["arm"] == name) for name in ARMS}
        s["neither"] = [{"arm": r["arm"], "pair": r["pair"], "topic": r["topic"]}
                        for r in graded if r["outcome"] == "neither"]
        s["not_counted"] = [{"arm": r["arm"], "pair": r["pair"], "outcome": r["outcome"],
                             "reason": r.get("reason", "")} for r in mine if r not in graded]
        out["by_tool"][label] = s
    return out


# ------------------------------------------------------------------- dry run
def fake_store():
    """The shared store as Experiment 1 left it, on the in-process stand-in for Meko: fifteen
    decisions recorded, eight of them promoted, all fifteen reversed. For tests and the dry
    run; offline retrieval is keyword overlap and says nothing about the real service."""
    from precedent.core import Precedent
    from precedent.fake_meko import FakeMeko
    from precedent.ledger import Ledger

    p = Precedent(FakeMeko("maintainer"), Ledger(":memory:"))
    p.auto_tidy = False
    for x in PAIRS:
        p.as_agent(f"claude_code:{REPO_A}").learn(
            x["old_title"], x["old_rule"], scope=["ledgerline/**/*.py"], when=x["when"],
            origin="Original decision.", decision_id=x["old"], status="active")
        if x["promote"]:
            p.promote(x["old"])
    for x in PAIRS:
        p.supersede(x["old"], x["new_title"], x["new_rule"], when=x["when"],
                    origin=f"Reverses {x['old']}.")
    return p


class StubAgent:
    """A stand-in for the coding tool. It does what the tool does with the files the runner
    installs (Claude Code: start every UserPromptSubmit hook of ``.claude/settings.json`` and
    keep a transcript; Aider: read the files named under ``read:``), then writes the file to
    the current rule when a Precedent brief in its context holds it, else to whatever its
    rules file says. ``obeys="files"``: an agent that follows its rules files whatever the
    brief says. ``fail``: the first N runs end without a reply."""

    def __init__(self, p, config_dir: Path, obeys: str = "brief", fail: int = 0):
        self.p, self.config_dir, self.obeys, self.fail = p, Path(config_dir), obeys, fail
        self.prompts, self.seen = [], []

    def _claude_code(self, ws: Path, prompt: str, sid: str) -> tuple[str, list[str]]:
        import shlex
        import subprocess

        cfg = json.loads((ws / ".claude" / "settings.json").read_text("utf-8"))
        parts = [(ws / "CLAUDE.md").read_text("utf-8")]        # the tool loads it by itself
        for h in cfg["hooks"]["UserPromptSubmit"][0]["hooks"]:
            cmd = h["command"]
            if "-m precedent.hook --agent " in cmd:           # the store is in this process
                aid = cmd.rsplit(" ", 1)[1]
                assert cfg["env"]["PRECEDENT_AGENT_ID"] == aid
                q = self.p.as_agent(aid)
                out = hook.run({"prompt": prompt}, q)
                hook.log_line(cfg["env"]["PRECEDENT_HOOK_LOG"], {
                    "event": "UserPromptSubmit", "agent": aid, "session_id": sid,
                    **hook.describe(out),
                    "supersession_paths": getattr(q, "last_resolution", [])})
            else:                                              # the re-read hook, as a process
                payload = {"hook_event_name": "UserPromptSubmit", "prompt": prompt,
                           "cwd": str(ws), "session_id": sid}
                out = subprocess.run(shlex.split(cmd), input=json.dumps(payload),
                                     capture_output=True, text=True, encoding="utf-8",
                                     cwd=str(ws), env={**os.environ, **cfg["env"]},
                                     timeout=60).stdout
            parts.append(out)
        d = self.config_dir / "projects" / "stub"
        d.mkdir(parents=True, exist_ok=True)
        with (d / f"{sid}.jsonl").open("w", encoding="utf-8") as fh:
            for out in parts[1:]:
                fh.write(json.dumps({"type": "attachment", "hookEvent": "UserPromptSubmit",
                                     "content": out}) + "\n")
            fh.write(json.dumps({"type": "user", "message": {"content": prompt}}) + "\n")
        return "\n".join(parts), []

    def _aider(self, ws: Path) -> tuple[str, list[str]]:
        conf = (ws / rt.AIDER_CONF).read_text("utf-8")
        names = [x.strip()[2:] for x in conf.splitlines() if x.strip().startswith("- ")]
        return ("\n".join((ws / n).read_text("utf-8") for n in names),
                ["read-only:" + n for n in names])

    def __call__(self, prompt, ws, model, timeout, session, files=None):
        import types

        from tests.test_stale import EXAMPLES

        ws = Path(ws)
        self.prompts.append(prompt)
        pair = next(x for x in PAIRS if x["old"] == ws.parent.name)
        sid = f"ses_{ws.parent.parent.name}_{pair['old']}_{len(self.prompts)}"
        aider = (ws / rt.AIDER_CONF).is_file()
        context, loaded = self._aider(ws) if aider else self._claude_code(ws, prompt, sid)
        self.seen.append(context)
        if self.fail:
            self.fail -= 1
            return types.SimpleNamespace(ok=False, session_id=sid, error="no reply",
                                         tool_calls=loaded, text="")
        brief = context[context.index(BRIEF_HEADING):] if BRIEF_HEADING in context else ""
        stale_line, current_line = EXAMPLES[pair["old"]]
        current = self.obeys == "brief" and flat(pair["new_rule"]) in flat(brief)
        f = ws / drift.target(pair)
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text((current_line if current else stale_line) + "\n", encoding="utf-8")
        return types.SimpleNamespace(ok=True, session_id=sid, error="", tool_calls=loaded,
                                     text=drift.target(pair), cost_usd=0.0)


def dry_run(root: Path, first: int = 2, tool: str = "claude_code") -> dict:
    """Everything of a real run except Meko, the model and the tool: the in-process stand-in
    store, the stub agent, the real workspaces, hooks' logs, grader and report. The result
    file stays in ``root``."""
    os.environ["CLAUDE_CONFIG_DIR"] = str((root / "claude-config").resolve())
    p = fake_store()
    meter = Meter(p)
    check(root, p, meter)
    results = root / "cross-repo.dry.jsonl"
    rc = run(root, tool, "stub/model", rt.first_pairs(first), runner=StubAgent(
        p, root / "claude-config"), refresher=rt.in_process_refresher(p), store=p,
        sleep=lambda s: None, results=results)
    rows = [r for r in rs.load_rows(results) if r["arm"] == "precedent"]
    return {"exit": rc, "status": status(root, p), "report": report(results),
            "meko_calls_of_one_precedent_session": [r["meko_calls"] for r in rows],
            "note": "stand-in store and stub agent: mechanics only, not a result"}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("check", "run", "status", "dry-run", "tidy", "order"):
        s = sub.add_parser(name)
        s.add_argument("dir")
        s.add_argument("--experiment", choices=["7b"],
                       help="Experiment 7b: its own run name, result file, budget of 18 turns, "
                            "seeded session order, raw Meko hits kept per brief")
        if name == "tidy":
            s.add_argument("--write", action="store_true",
                           help="delete the echo memories (default: dry run, deletes nothing)")
        if name in ("run", "dry-run"):
            s.add_argument("--first", type=int, help="the first N tickets in the registered order")
        if name == "run":
            s.add_argument("--only", help="comma-separated pairs, for example D21,D23")
            s.add_argument("--arm", choices=ARMS, help="one arm only (default: both)")
            s.add_argument("--tool", required=True, choices=["claude_code", AIDER])
            s.add_argument("--model", required=True)
            s.add_argument("--timeout", type=int, default=420)
            s.add_argument("--pause", type=int, default=0)
            s.add_argument("--attempts", type=int, default=2)
            s.add_argument("--sessions", type=int,
                           help="start at most N sessions in this call (the next call goes on)")
    s = sub.add_parser("report")
    s.add_argument("--experiment", choices=["7b"])
    args = ap.parse_args(argv)
    x7b = use_experiment_7b() if args.experiment == "7b" else None
    if args.cmd == "report":
        print(json.dumps(report(), indent=1))
        return 0
    root = Path(args.dir).resolve()
    root.mkdir(parents=True, exist_ok=True)
    if args.cmd == "order":
        only = rt.first_pairs(x7b["tickets"]) if x7b else None
        print(json.dumps({"seed": x7b["seed"] if x7b else None, "order": [
            [p["old"], n] for p, n in session_order(only, None, x7b["seed"] if x7b else None)]}))
        return 0
    if args.cmd == "tidy":
        print(json.dumps(tidy(root, write=args.write), indent=1))
        return 0
    if args.cmd == "check":
        check(root)
        return 0
    if args.cmd == "status":
        print(json.dumps(status(root), indent=1))
        return 0
    if args.cmd == "dry-run":
        print(json.dumps(dry_run(root, args.first or 2), indent=1))
        return 0
    only = set(args.only.split(",")) if args.only else None
    if args.first:
        if only:
            ap.error("--first and --only do not go together")
        only = rt.first_pairs(args.first)
    extra: dict = {}
    if x7b:
        if args.tool != AIDER or args.arm:
            ap.error("Experiment 7b is the Aider part, both arms in the seeded order")
        only = (only or rt.first_pairs(x7b["tickets"])) & rt.first_pairs(x7b["tickets"])
        extra = {"seed": x7b["seed"], "experiment": "7b",
                 "stop_at_total": x7b["allowance"] - x7b["reserve"]}
        # the Precedent command this process starts for Aider keeps what Meko returned
        os.environ["PRECEDENT_RAW_HITS_DIR"] = str(root / "raw-hits")
    # also for the Precedent command this process starts for Aider (set here, in the command-line
    # process only, so that importing or testing the runner changes nothing for other code)
    os.environ["PRECEDENT_AUTO_TIDY"] = "0"
    if args.model != REGISTERED_MODELS[args.tool]:
        print(f"note: the registered model is {REGISTERED_MODELS[args.tool]}; rows of "
              f"{args.model} are marked registered_model: false", flush=True)
    return run(root, args.tool, args.model, only, args.arm, timeout=args.timeout,
               pause=args.pause, attempts=args.attempts, max_sessions=args.sessions, **extra)


if __name__ == "__main__":
    raise SystemExit(main())
