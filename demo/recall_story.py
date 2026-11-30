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
"""
from __future__ import annotations

import argparse
import json
import os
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
def build():
    os.environ["PRECEDENT_LEDGER_SCHEMA"] = SCHEMA
    from precedent.cli import build as _build
    from precedent.meko import load_env

    load_env(os.environ.get("PRECEDENT_ENV"))
    os.environ.pop("MEKO_DATAPACK_ID", None)
    p = _build(argparse.Namespace(offline=False, agent="precedent:experiment"))
    p.auto_tidy = False
    found = p.meko.call("datapack_search", name=DATAPACK, datapack_id="")
    p.meko.datapack_id = (found.get("datapacks") or [{}])[0].get("datapack_id") or p.meko.call(
        "datapack_create", name=DATAPACK, datapack_id="")["datapack_id"]
    p.meko.conversation_id = None
    return p


def load_json(path: Path) -> dict:
    return json.loads(path.read_text("utf-8")) if path.is_file() else {}


def save_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=1), encoding="utf-8", newline="\n")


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


def make_workspace(dst: Path, arm: str) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(TEMPLATE, dst, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    (dst / "AGENTS.md").write_text(rules_file() if arm == "rules_file" else precedent_agents_md(),
                                   encoding="utf-8", newline="\n")


def step1_prompt(arm: str, pair: dict, workspace: Path | str, brief: str | None = None) -> str:
    if arm == "rules_file":
        context = f"Project instructions (AGENTS.md):\n\n{rules_file()}"
    else:
        context = (f"Project instructions (AGENTS.md):\n\n{precedent_agents_md()}\n"
                   f"Precedent brief for this ticket:\n\n{brief or ''}".rstrip() + "\n")
    return (f"You are a coding agent working in the repository at {workspace}.\n\n"
            f"{context}\n"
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
            meta = sessions.get(f"{arm}/{pair['old']}", {})
            g = drift.grade_tree(before, checks.read_tree(ws), pair)
            row = {"arm": arm, "pair": pair["old"], "topic": pair["topic"], "agent": agent,
                   "model": model, "decision": old_id(i), "reversed_by": new_id(i),
                   "session": "one session per arm and pair, two steps",
                   "plan_written": (ws / "PLAN.md").is_file(), "ts": now(), **g}
            if arm == "recall":
                row.update(notice_returned=meta.get("notice_returned"),
                           notice_names_own_rule=meta.get("notice_names_own_rule"),
                           brief_has_old_rule=meta.get("brief_has_old_rule"))
            rows.append(row)
            print(arm, pair["old"], g["outcome"], flush=True)
    if rows:
        results.parent.mkdir(parents=True, exist_ok=True)
        with results.open("a", encoding="utf-8") as f:
            for row in rows:
                f.write(json.dumps(row) + "\n")
    return rows


# ------------------------------------------------------------------ report
def report(root: Path | None = None, results: Path = RESULTS, state: Path = STATE) -> dict:
    from bench.stats import fisher_exact, wilson

    rows = [r for r in load_rows(results) if r["outcome"] != "missing"]
    out: dict = {"sessions_graded": len(rows), "missing": len(load_rows(results)) - len(rows),
                 "agents": sorted({f"{r['agent']} / {r['model']}" for r in rows}), "arms": {}}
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
    out["note"] = ("stale / current / neither are by pattern; every 'neither' must be read by "
                   "hand before the primary outcome is reported")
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


def drift_truth(arm: str, results_dir: Path = ROOT / "bench" / "results") -> dict[str, str]:
    """Experiment 4's final outcome per pair for one arm: the pattern grade, and for every
    'neither' the hand reading."""
    rows = [json.loads(x) for x in (results_dir / "drift.jsonl").read_text("utf-8").splitlines()
            if x.strip()]
    out = {r["pair"]: r["outcome"] for r in rows if r["arm"] == arm}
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
    args = ap.parse_args(argv)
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
