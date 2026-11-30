"""Does a model judge fix the precision of regular-expression checks?

On Backstage the checks flagged 60 lines in 13 merged pull requests, and a
reading of every line (published before this script was written, in
bench/results/history-backstage-reading.json) found 1 real break and 59
allowed exceptions. This script gives the same 60 lines to the model judge
(`precedent/judge.py`), with the ADR text, and compares its answers with that
reading. As controls it adds the lines from the ledgerline benchmark that the
grader counted as real violations: a judge that waives those is useless.

    python -m bench.judge_eval --model gemini-3-flash-preview

Free tier only: a handful of requests, several flagged lines per request.
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "bench" / "results" / "judge-eval.json"


def backstage_items() -> list[dict]:
    from bench import history
    from precedent import bootstrap

    cache = history.cache_dir()
    cands = {c.adr_number: c for c in bootstrap.scan(cache / "repo") if c.kind == "adr"}
    hist = json.loads((ROOT / "bench/results/history-backstage.json").read_text("utf-8"))
    reading = json.loads((ROOT / "bench/results/history-backstage-reading.json").read_text("utf-8"))
    label = {}
    for name, c in reading["classes"].items():
        for where in c["where"]:
            label[where] = "break" if name == "real break" else "exception"
    items = []
    for r in hist["pull_requests"]:
        for f in r["precedent"]:
            c = cands[int(f["decision_id"][3:])]
            items.append({"set": "backstage", "ref": f"#{r['number']}", "decision_id": f["decision_id"],
                          "title": c.title, "rule": c.rule, "file": f["file"], "code": f["snippet"],
                          "truth": label[f"#{r['number']} {f['file']}:{f['line']}"]})
    return items


def control_items() -> list[dict]:
    trace = json.loads((ROOT / "docs/trace.json").read_text("utf-8"))
    led = next(p for p in trace["projects"] if p["label"] == "ledgerline")
    items = []
    for b in led["blocks"]:
        for f in b["findings"]:
            d = led["decisions"].get(f["decision"])
            if d and f["kind"] == "ban":
                items.append({"set": "ledgerline", "ref": b["ref"], "decision_id": f["decision"],
                              "title": d["title"], "rule": d["rule"], "file": f["file"],
                              "code": f["code"], "truth": "break"})
    return items


def main(argv: list[str] | None = None) -> int:
    from precedent import judge
    from precedent.meko import load_env

    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--model", default="gemini-3-flash-preview")
    ap.add_argument("--batch", type=int, default=20)
    ap.add_argument("--pause", type=int, default=20)
    args = ap.parse_args(argv)
    load_env(os.environ.get("PRECEDENT_GEMINI_ENV"))
    items = backstage_items() + control_items()
    done = json.loads(OUT.read_text("utf-8")) if OUT.is_file() else {"model": args.model, "items": []}
    ask = judge.gemini(args.model)
    for start in range(len(done["items"]), len(items), args.batch):
        chunk = items[start:start + args.batch]
        ops = judge.opinions(ask, chunk)
        if all(o["reason"] == "no usable answer from the judge" for o in ops):
            print("no answer for this batch; stopping (run again to resume)")
            return 1
        for it, op in zip(chunk, ops):
            done["items"].append({k: it[k] for k in ("set", "ref", "decision_id", "file", "code", "truth")}
                                 | {"judge": op["verdict"], "reason": op["reason"]})
        OUT.write_text(json.dumps(done, indent=1), encoding="utf-8")
        print(start + len(chunk), "of", len(items), flush=True)
        time.sleep(args.pause)
    summary = {}
    for name in ("backstage", "ledgerline"):
        rows = [r for r in done["items"] if r["set"] == name]
        summary[name] = {
            "lines": len(rows),
            "real_breaks": sum(r["truth"] == "break" for r in rows),
            "real_breaks_kept": sum(r["truth"] == "break" and r["judge"] != "exception" for r in rows),
            "exceptions": sum(r["truth"] == "exception" for r in rows),
            "exceptions_waived": sum(r["truth"] == "exception" and r["judge"] == "exception" for r in rows),
            "blocking_after_judge": sum(r["judge"] != "exception" for r in rows),
            "unclear": sum(r["judge"] == "unclear" for r in rows)}
    done["summary"] = summary
    done["requests"] = -(-len(items) // args.batch)
    OUT.write_text(json.dumps(done, indent=1), encoding="utf-8")
    print(json.dumps(summary, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
