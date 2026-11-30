"""Summarise benchmark results into JSON and Markdown tables.

    python -m bench.report --label main            # prints Markdown
    python -m bench.report --label main --json     # machine-readable summary
"""
from __future__ import annotations

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

from .tasks import TASKS

ROOT = Path(__file__).resolve().parent.parent
ARM_ORDER = ["none", "stuffed", "precedent"]
ARM_NAME = {"none": "No shared context", "stuffed": "Stuffed rules file",
            "precedent": "Precedent + Meko"}


def load(label: str, balanced: bool = True) -> list[dict]:
    """Rows of one result file, or of several: ``"v2,v2r2"`` pools repeat passes.

    Within a file a re-run replaces the earlier row. Arms are compared on
    identical cells only: a (pass, model, ticket) is kept when all three arms ran.
    """
    latest: dict[tuple, dict] = {}
    for one in label.split(","):
        path = ROOT / "bench" / "results" / f"{one}.jsonl"
        if not path.is_file():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            r["label"] = one
            latest[(one, r["model"], r["arm"], r["task"])] = r
    rows = list(latest.values())
    if not balanced:
        return rows
    complete = {(lb, m, t) for (lb, m, _a, t) in latest
                if all(latest.get((lb, m, a, t), {}).get("agent_ok") for a in ARM_ORDER)}
    return [r for r in rows if (r["label"], r["model"], r["task"]) in complete]


def summarise(rows: list[dict]) -> dict:
    groups: dict[tuple, list[dict]] = defaultdict(list)
    for r in rows:
        if r.get("agent_ok"):
            groups[(r["model"], r["arm"])].append(r)
    failed = [r for r in rows if not r.get("agent_ok")]
    out: dict = {"cells": [], "per_decision": {}, "agent_failures": len(failed),
                 "token_method": rows[0].get("token_method") if rows else None}
    for (model, arm), rs in sorted(groups.items(), key=lambda kv: (kv[0][0],
                                                                   ARM_ORDER.index(kv[0][1]))):
        applicable = sum(len(r["applicable"]) for r in rs)
        violations = sum(r["violations"] for r in rs)
        cell = {
            "model": model, "arm": arm, "runs": len(rs),
            "checks": applicable, "violations": violations,
            "violation_rate": round(violations / applicable, 4) if applicable else 0.0,
            "runs_with_violation": sum(1 for r in rs if r["violations"]),
            "functional_pass": sum(1 for r in rs if r["functional_pass"]),
            "suite_pass": sum(1 for r in rs if r["suite_pass"]),
            "context_tokens": round(mean(r["context_tokens"] for r in rs)),
            "prompt_tokens": round(mean(r["prompt_tokens"] for r in rs)),
            "uncached_input_tokens": round(mean(r["input_tokens"] for r in rs)),
            "output_tokens": round(mean(r["output_tokens"] for r in rs)),
            "steps": round(mean(r["steps"] for r in rs), 1),
            "seconds": round(mean(r["seconds"] for r in rs if not r.get("seconds_excluded")), 1),
        }
        if arm == "precedent":
            recalls = [r["recall"] for r in rs if "recall" in r]
            precisions = [len(set(r["brief_decisions"]) & set(r["applicable"]))
                          / len(r["brief_decisions"]) for r in rs if r.get("brief_decisions")]
            cell["brief_recall"] = round(mean(recalls), 3) if recalls else None
            cell["brief_precision"] = round(mean(precisions), 3) if precisions else None
            cell["match_quality"] = dict(sorted(
                (q, sum(1 for r in rs if r.get("match_quality") == q))
                for q in {r.get("match_quality") for r in rs}))
        out["cells"].append(cell)
    per: dict[str, dict[str, list[int]]] = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for r in rows:
        if not r.get("agent_ok"):
            continue
        for d in r["applicable"]:
            per[d][r["arm"]][1] += 1
            if d in r["violated"]:
                per[d][r["arm"]][0] += 1
    out["per_decision"] = {d: {a: v for a, v in arms.items()} for d, arms in sorted(per.items())}
    # all models pooled, per arm
    pooled = {}
    for arm in ARM_ORDER:
        rs = [r for r in rows if r.get("agent_ok") and r["arm"] == arm]
        if not rs:
            continue
        checks = sum(len(r["applicable"]) for r in rs)
        pooled[arm] = {
            "runs": len(rs), "checks": checks, "violations": sum(r["violations"] for r in rs),
            "violation_rate": round(sum(r["violations"] for r in rs) / checks, 4),
            "functional_pass_rate": round(sum(1 for r in rs if r["functional_pass"]) / len(rs), 3),
            "context_tokens": round(mean(r["context_tokens"] for r in rs)),
            "prompt_tokens": round(mean(r["prompt_tokens"] for r in rs)),
            "seconds": round(mean(r["seconds"] for r in rs if not r.get("seconds_excluded")), 1)}
    out["pooled"] = pooled
    return out


def markdown(s: dict) -> str:
    lines = ["| Model | Context arm | Runs | Decision checks violated | Runs with a violation | "
             "Hidden test passed | Context tokens | Prompt tokens per run | Seconds |",
             "|---|---|---|---|---|---|---|---|---|"]
    for c in s["cells"]:
        lines.append(
            f"| {c['model'].split('/')[-1]} | {ARM_NAME[c['arm']]} | {c['runs']} | "
            f"{c['violations']}/{c['checks']} ({100 * c['violation_rate']:.0f}%) | "
            f"{c['runs_with_violation']}/{c['runs']} | {c['functional_pass']}/{c['runs']} | "
            f"{c['context_tokens']:,} | {c['prompt_tokens']:,} | {c['seconds']} |")
    lines += ["", "| Decision | " + " | ".join(ARM_NAME[a] for a in ARM_ORDER) + " |",
              "|---|---|---|---|"]
    for d, arms in s["per_decision"].items():
        lines.append(f"| {d} | " + " | ".join(
            f"{arms[a][0]}/{arms[a][1]}" if a in arms else "-" for a in ARM_ORDER) + " |")
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--label", default="main")
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--out", help="also write the JSON summary to this path")
    args = ap.parse_args(argv)
    s = summarise(load(args.label))
    s["tasks"] = len({r["task"] for r in load(args.label)})
    s["tasks_defined"] = len(TASKS)
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(json.dumps(s, indent=2), encoding="utf-8")
    print(json.dumps(s, indent=2) if args.json else markdown(s))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
