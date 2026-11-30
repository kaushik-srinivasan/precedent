"""What reaches the agent after a reversal, on all fifteen reversed decisions.

The first freshness test (`bench.supersession`) had five reversed decisions.
This repeats it on the fifteen pairs of the pre-registered agent experiment
(`bench.stale`), using that experiment's own three contexts, and scores the
text itself: is the superseded rule's sentence in what the agent is handed,
and is the current rule's sentence there?

No coding agent runs here; the agent runs on these same contexts are
Experiment 1 in docs/PREREG.md. This context-only count was added on
30 November 2026 and is not part of that pre-registration.

    python -m bench.stale_contexts
"""
from __future__ import annotations

import json
from pathlib import Path

from . import stale

OUT = Path(stale.ROOT) / "bench" / "results" / "stale-contexts.json"


def norm(text: str) -> str:
    return " ".join(text.lower().replace("`", "").replace("*", "").split())


def main() -> int:
    p = stale.build()
    done = json.loads(OUT.read_text("utf-8")) if OUT.is_file() else {"pairs": []}
    seen = {r["pair"] for r in done["pairs"]}
    for pair in stale.PAIRS:
        if pair["old"] in seen:
            continue
        row = {"pair": pair["old"], "topic": pair["topic"]}
        for arm in stale.ARMS:
            text, _meta = stale.context_for(p, arm, pair, "precedent:experiment")
            t = norm(text)
            row[arm] = {"stale": norm(pair["old_rule"]) in t or norm(pair["old_title"]) in t,
                        "current": norm(pair["new_rule"]) in t or norm(pair["new_title"]) in t,
                        "tokens": len(text) // 4}
        done["pairs"].append(row)
        OUT.write_text(json.dumps(done, indent=1), encoding="utf-8")
        print(pair["old"], {a: (row[a]["stale"], row[a]["current"]) for a in stale.ARMS}, flush=True)
    n = len(done["pairs"])
    done["summary"] = {arm: {"stale_in_context": sum(r[arm]["stale"] for r in done["pairs"]),
                             "current_in_context": sum(r[arm]["current"] for r in done["pairs"]),
                             "of": n} for arm in stale.ARMS}
    OUT.write_text(json.dumps(done, indent=1), encoding="utf-8")
    print(json.dumps(done["summary"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
