"""Run the review agent over finished benchmark workspaces.

    python -m bench.review_runs --label main --arm none

For each graded run of one arm, the review agent reviews the agent's change
exactly as it would review a pull request (Meko retrieval, ledger checks,
artifact, trace, findings into Postgres). Its findings are then compared with
the grader's ground truth: the grader knows which decisions apply to each
ticket, the reviewer has to work that out from triggers.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path

from precedent import checks
from precedent.cli import build

from .report import load
from .run import ROOT, TEMPLATE, load_decisions


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--label", default="main")
    ap.add_argument("--arm", default="none")
    ap.add_argument("--workdir", default=os.environ.get("PRECEDENT_BENCH_DIR",
                                                        str(ROOT / "bench" / "runs")))
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args(argv)
    p = build(argparse.Namespace(offline=args.offline, agent="precedent:reviewer"))
    base = checks.read_tree(TEMPLATE)
    decisions = load_decisions()
    out_path = ROOT / "bench" / "results" / f"{args.label}-reviews-{args.arm}.jsonl"
    done = set()
    if out_path.is_file():
        done = {(r["model"], r["task"]) for r in map(json.loads, out_path.read_text().splitlines())}
    tp = fp = fn = 0
    for r in sorted(load(args.label), key=lambda r: (r["model"], r["task"])):
        if r["arm"] != args.arm or not r.get("agent_ok") or (r["model"], r["task"]) in done:
            continue
        run_dir = Path(args.workdir) / args.label / r["model"].replace("/", "_") / r["arm"] / r["task"]
        head = {k: v for k, v in checks.read_tree(run_dir).items() if "test_hidden_" not in k}
        author = f"opencode-{r['model'].split('/')[-1].split('-')[0]}:ledgerline"
        rev = p.review(base, head, f"{r['task']}-{author.split(':')[0]}-{args.arm}",
                       author_agent=author)
        found = {f["decision_id"] for f in rev.findings}
        # ground truth: what the grader found for the ticket's own decisions, plus any other
        # decision the current checks flag in the same change
        truth = set(r["violated"]) | set(checks.violated_ids(decisions, checks.added_lines(base, head)))
        rec = {"model": r["model"], "task": r["task"], "arm": args.arm, "verdict": rev.verdict,
               "found": sorted(found), "truth": sorted(truth), "surfaced": rev.surfaced,
               "artifact": rev.artifact_hash, "conversation_id": rev.conversation_id}
        with out_path.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps(rec) + "\n")
        print(f"{r['task']} {author:<32} {rev.verdict:<5} found={sorted(found)} truth={sorted(truth)}",
              flush=True)
    for rec in map(json.loads, out_path.read_text().splitlines()):
        found, truth = set(rec["found"]), set(rec["truth"])
        tp += len(found & truth)
        fp += len(found - truth)
        fn += len(truth - found)
    print(f"review agent vs grader ground truth: true positives {tp}, false positives {fp}, "
          f"missed {fn}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
