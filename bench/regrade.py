"""Re-apply corrected decision checks to stored benchmark rows.

When reading the code shows that a check produced a false positive, the
check is narrowed and every stored run is judged again by the narrowed check,
in all arms and passes alike. Each row keeps the findings that caused its
violations (file, line, the offending line of code), so a narrowed ``ban``
pattern can be re-applied to exactly those lines without the workspace. A
finding of kind "missing" (a required pattern was absent) always stands.

This can only remove violations, never add them, which is the right
direction for a narrowed check. Tokens, timings and test results are untouched.

    python -m bench.regrade --labels main,v2,v2r2
"""
from __future__ import annotations

import argparse
import json
import re

from .run import ROOT, load_decisions


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--labels", default="main,v2,v2r2")
    args = ap.parse_args(argv)
    bans = {d["id"]: [re.compile(p) for p in d.get("ban") or []] for d in load_decisions()}
    for label in args.labels.split(","):
        path = ROOT / "bench" / "results" / f"{label}.jsonl"
        if not path.is_file():
            continue
        rows = [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]
        changed = 0
        for r in rows:
            if not r.get("violated"):
                continue
            keep = []
            for f in r.get("findings") or []:
                if f["kind"] != "ban" or any(rx.search(f["snippet"]) for rx in bans.get(f["decision_id"], [])):
                    keep.append(f)
            violated = sorted({f["decision_id"] for f in keep})
            # a decision whose findings were truncated out of the stored list is left as it was
            stored = {f["decision_id"] for f in r.get("findings") or []}
            violated = sorted(set(violated) | (set(r["violated"]) - stored))
            if violated != r["violated"]:
                changed += 1
                r.setdefault("regraded_from", r["violated"])
                print(f"{label} {r['model'].split('/')[-1]} {r['task']} {r['arm']}: "
                      f"{r['violated']} -> {violated}")
                r["violated"], r["violations"], r["findings"] = violated, len(violated), keep
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        print(f"{label}: {changed} rows changed")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
