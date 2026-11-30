"""Scale: context size and brief recall as decisions grow from 20 to 200.

Pre-registered in docs/PREREG.md. No coding agent runs here. A fresh datapack is filled in
stages with the fifteen ledgerline decisions plus distractor decisions taken from the
organisation handbooks; at each stage the twenty tickets (ten benchmark, ten held-out) ask
for a brief.

    python -m bench.scale            # resumable; writes bench/results/scale.json
"""
from __future__ import annotations

import argparse
import json
import os
import re
import time
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "bench" / "results" / "scale.json"
DATAPACK = "precedent-scale"
STAGES = (20, 50, 100, 200)
CAP = 3000
RULE_RX = re.compile(r"\b(must|never|always|should|required|not allowed|may not|is banned)\b", re.I)


def distractors() -> list[dict]:
    """Rule-like sentences from the organisation handbooks, in a fixed order."""
    out, seen = [], set()
    for path in sorted((ROOT / "demo" / "standards" / "org").glob("*.md")):
        area = path.stem.replace("-", " ")
        pieces = []
        for raw in path.read_text(encoding="utf-8").splitlines():
            if raw.startswith(("#", "|")) or not raw.strip():
                continue
            bullet = bool(re.match(r"^\s*([-*]|\d+\.)\s", raw))
            text = re.sub(r"\*\*|`", "", re.sub(r"^[\s>*\-\d.]+", "", raw)).strip()
            # a bullet is one rule; a paragraph is split into sentences
            pieces += [text] if bullet else re.split(r"(?<=[.!?])\s+(?=[A-Z])", text)
        for line in pieces:
            line = line.strip()
            rule_like = RULE_RX.search(line) or re.search(r"\d", line)
            if not (70 <= len(line) <= 260) or not rule_like or line.endswith(":"):
                continue
            key = line[:50].lower()
            if key in seen:
                continue
            seen.add(key)
            words = line.split()
            out.append({"title": " ".join(words[:8]).rstrip(",.;:"), "rule": line,
                        "when": f"work touches {area}", "scope": []})
    # interleave areas so every stage mixes handbooks
    by_area: dict[str, list[dict]] = {}
    for d in out:
        by_area.setdefault(d["when"], []).append(d)
    mixed, pools = [], [list(v) for v in by_area.values()]
    while any(pools):
        for pool in pools:
            if pool:
                mixed.append(pool.pop(0))
    return mixed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.parse_args(argv)
    os.environ["PRECEDENT_LEDGER_SCHEMA"] = "scale"
    from precedent.cli import build
    from precedent.meko import load_env
    from precedent.tokens import METHOD, count_tokens

    from .heldout import HELDOUT
    from .tasks import TASKS

    load_env(os.environ.get("PRECEDENT_ENV"))
    os.environ.pop("MEKO_DATAPACK_ID", None)
    p = build(argparse.Namespace(offline=False, agent="precedent:scale"))
    p.auto_tidy = False
    found = p.meko.call("datapack_search", name=DATAPACK, datapack_id="")
    p.meko.datapack_id = (found.get("datapacks") or [{}])[0].get("datapack_id") or p.meko.call(
        "datapack_create", name=DATAPACK, datapack_id="")["datapack_id"]
    p.meko.conversation_id = None
    print("datapack", DATAPACK, p.meko.datapack_id, flush=True)

    core = json.loads((ROOT / "demo/standards/decisions.json").read_text(encoding="utf-8"))
    extra = distractors()
    if len(core) + len(extra) < STAGES[-1]:
        raise SystemExit(f"only {len(core) + len(extra)} decisions available")
    tickets = [{"id": t["id"], "prompt": t["prompt"], "applicable": t["applicable"]}
               for t in TASKS] + [{"id": t["id"], "prompt": t["prompt"],
                                   "applicable": t["applicable"]} for t in HELDOUT]
    result = json.loads(OUT.read_text("utf-8")) if OUT.is_file() else {"stages": []}
    done = {s["decisions"] for s in result["stages"]}
    cid = p.meko.new_conversation("scale experiment", {"kind": "experiment"})
    p.meko.conversation_id = cid
    for n in STAGES:
        have = p.ledger.execute("SELECT COUNT(*) AS n FROM decisions")[0]["n"]
        while have < n:
            if have < len(core):
                d = core[have]
                p.as_agent("maintainer").learn(
                    d["title"], d["rule"], scope=d["scope"], ban=d["ban"], require=d["require"],
                    trigger=d["trigger"], when=d.get("when", ""), origin=d.get("origin", ""),
                    decision_id=d["id"], status="active")
            else:
                d = extra[have - len(core)]
                p.as_agent("maintainer").learn(
                    d["title"], d["rule"], when=d["when"], origin="Organisation handbook.",
                    decision_id=f"D{have + 1:03d}", status="active")
            have += 1
            if have % 25 == 0:
                print("  recorded", have, flush=True)
        if n in done:
            continue
        time.sleep(25)
        decisions = p.ledger.decisions()
        lines = [f"- {d['id']} {d['title']}: {d['rule']}" for d in decisions]
        full_tokens = count_tokens("\n".join(lines))
        fit, used = 0, 0
        for line in lines:  # order recorded: the ledgerline decisions come first
            t = count_tokens(line + "\n")
            if used + t > CAP:
                break
            used += t
            fit += 1
        rows = []
        for t in tickets:
            b = p.brief(t["prompt"], title=f"scale {n}: {t['id']}")
            want, got = set(t["applicable"]), set(b.decision_ids)
            rows.append({"ticket": t["id"], "tokens": b.tokens, "brief": b.decision_ids,
                         "recall": round(len(want & got) / len(want), 3),
                         "match_quality": b.match_quality})
        stage = {
            "decisions": n, "brief_tokens": round(mean(r["tokens"] for r in rows)),
            "brief_recall": round(mean(r["recall"] for r in rows), 3),
            "brief_recall_benchmark": round(mean(r["recall"] for r in rows[:len(TASKS)]), 3),
            "brief_recall_heldout": round(mean(r["recall"] for r in rows[len(TASKS):]), 3),
            "rules_file_tokens": full_tokens, "capped_file_decisions": fit,
            "capped_coverage_recorded_order": 1.0 if fit >= len(core) else round(fit / len(core), 3),
            "capped_coverage_random": round(min(1.0, fit / n), 3),
            "token_method": METHOD, "rows": rows}
        result["stages"].append(stage)
        OUT.write_text(json.dumps(result, indent=1), encoding="utf-8")
        print(json.dumps({k: v for k, v in stage.items() if k != "rows"}), flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
