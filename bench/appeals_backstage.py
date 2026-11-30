"""Would the appeals logic have caught Backstage's unwritten reversal of ADR003?

`bench/results/judge-eval.json` holds the 60 lines the checks flagged in 13 merged
Backstage pull requests and what the model judge said about each. 59 of them are under
ADR003 (avoid default exports); the judge waived 55 of those with a written reason. This
script replays those recorded answers through `Precedent.review()`, pull request by pull
request in the order they are recorded, and writes down what the appeals logic does: how
many appeals are filed, at which appeal the amendment is proposed, and its text.

Offline: the in-process fake stands in for Meko, the ledger is SQLite in memory, and the
judge is the recorded answers (no model is called).

    python -m bench.appeals_backstage
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCE = ROOT / "bench" / "results" / "judge-eval.json"
OUT = ROOT / "bench" / "results" / "appeals-backstage.json"

# docs/architecture-decisions/adr003-avoid-default-exports.md in backstage/backstage, as
# `precedent bootstrap` reads it
ADR003 = {
    "id": "ADR003", "title": "Avoid Default Exports and Prefer Named Exports",
    "rule": "We will stop using default exports except when absolutely necessary (such as "
            "[`React.lazy`](https://18.react.dev/reference/react/lazy) modules). A workaround "
            "exists for those that would prefer to never use `default`:",
    # the two forms of default export among the recorded lines
    "ban": [r"^\s*export\s+default\b", r"^\s*export\s*\{[^}]*\bas\s+default\b"],
}
ITEM_RX = re.compile(r"^(\d+)\. decision (\S+) \| file (.+?) \| code: ")


def main() -> int:
    from precedent.core import Precedent
    from precedent.fake_meko import FakeMeko
    from precedent.ledger import Ledger

    source = json.loads(SOURCE.read_text("utf-8"))
    items = [i for i in source["items"] if i["set"] == "backstage" and i["decision_id"] == "ADR003"]
    p = Precedent(FakeMeko("precedent:review"), Ledger(":memory:"))
    p.learn(ADR003["title"], ADR003["rule"], ban=ADR003["ban"], decision_id="ADR003",
            status="active", origin="ADR in docs/architecture-decisions/adr003-avoid-default-"
                                    "exports.md")
    refs: list[str] = []
    for i in items:
        if i["ref"] not in refs:
            refs.append(i["ref"])
    pulls, proposed = [], None
    for ref in refs:
        mine = {i["file"]: i for i in items if i["ref"] == ref}

        def recorded(prompt: str) -> str:
            out = []
            for line in prompt.splitlines():
                m = ITEM_RX.match(line)
                if m:
                    it = mine[m.group(3)]
                    out.append({"n": int(m.group(1)), "verdict": it["judge"],
                                "reason": it["reason"]})
            return json.dumps(out)

        before = len(p.appeals("ADR003"))
        r = p.review({}, {f: i["code"] + "\n" for f, i in mine.items()}, ref,
                     author_agent="backstage contributor", judge=recorded)
        flagged = len(r.waived) + len(r.findings)
        if flagged != len(mine):
            raise SystemExit(f"{ref}: the check flagged {flagged} of {len(mine)} recorded lines")
        row = {"ref": ref, "lines_flagged": flagged, "waived_by_judge": len(r.waived),
               "still_blocking": len(r.findings), "appeals_after": before + len(r.waived)}
        if r.amendments:
            a = r.amendments[0]
            d = p.ledger.decision(a["proposal_id"])
            proposed = {"at_appeal": a["appeals"], "in_pull_request": ref,
                        "pull_request_number_in_replay": len(pulls) + 1,
                        "proposal_id": d["id"], "status": d["status"], "title": d["title"],
                        "rule": d["rule"], "origin": d["origin"],
                        "memory": p.meko.s["memories"][d["memory_id"]]["memory"]}
            row["amendment_proposed"] = d["id"]
        pulls.append(row)
    appeals = p.appeals("ADR003")
    reasons: dict[str, int] = {}
    for a in appeals:
        reasons[a["reason"]] = reasons.get(a["reason"], 0) + 1
    x = p.explain("ADR003")
    out = {
        "source": "bench/results/judge-eval.json (Backstage rows under ADR003, judge "
                  + source["model"] + ")",
        "offline": "in-process fake for Meko, SQLite ledger, recorded judge answers",
        "threshold": p.appeal_threshold(),
        "lines_replayed": len(items), "pull_requests": len(refs),
        "appeals": len(appeals),
        "appeals_by_source": {s: sum(1 for a in appeals if a["source"] == s)
                              for s in sorted({a["source"] for a in appeals})},
        "appeals_with_a_written_reason": sum(1 for a in appeals if a["reason"]),
        "distinct_reasons": len(reasons),
        "still_blocking_after_judge": sum(r["still_blocking"] for r in pulls),
        "amendment": proposed,
        "amendments_proposed_in_total": len(p.ledger.execute(
            "SELECT id FROM events WHERE kind = 'amendment_proposed'")),
        "explain": {"appeals": x["appeals"], "open_appeals": x["open_appeals"],
                    "amendment": x["amendment"]},
        "per_pull_request": pulls,
        "reasons": [{"reason": k, "appeals": v}
                    for k, v in sorted(reasons.items(), key=lambda kv: -kv[1])],
        "scope_of_the_claim": "Recorded answers of one model on 59 flagged lines under one ADR "
                              "in a sample of merged pull requests. It shows what the appeals "
                              "logic does with them, not that Backstage's rules are stale.",
    }
    OUT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: out[k] for k in ("appeals", "distinct_reasons",
                                          "still_blocking_after_judge", "amendment")}, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
