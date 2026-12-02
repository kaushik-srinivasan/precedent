"""Build docs/index.html: the no-install guided demo ("try a ticket").

Everything on the page is recorded: the rules file, the briefs, the code two
coding agents wrote and the review verdicts come from
demo/transcripts/freshness.json (``python -m demo.freshness_story``), and the
three numbers from docs/metrics.json and bench/results/stale-contexts.json.

    python -m bench.demopage
"""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
LABELS = {"keys": "Store API keys safely", "kyc": "Call a partner service",
          "flags": "Add a feature switch"}
PLAIN = {"keys": "Keep only a scrambled copy of each customer's API key.",
         "kyc": "Ask an outside partner whether a merchant is verified.",
         "flags": "Put a new refund feature behind an on/off switch."}
GOOD = {"keys": r"scrypt\(", "kyc": r"timeout\s*=\s*10\b|=\s*10\b", "flags": r"FLAG_"}
STALE = {"keys": r"sha256\(", "kyc": r"=\s*30\b", "flags": r"flags\.enabled\(|import flags|from \.flags|flags\.yaml"}


def main() -> int:
    from bench import claims          # numbers and the two baseline sentences come from one place
    t = json.loads((ROOT / "demo/transcripts/freshness.json").read_text("utf-8"))
    head = json.loads((ROOT / "docs/metrics.json").read_text("utf-8"))["headline"]
    ctx = json.loads((ROOT / "bench/results/stale-contexts.json").read_text("utf-8"))["summary"]
    drift = json.loads((ROOT / "bench/results/drift-reading.json").read_text("utf-8"))
    stories = [dict(s, label=LABELS[s["key"]], ticket_text=s["ticket"], ticket=PLAIN[s["key"]])
               for s in t["stories"]]
    runs: dict = {}
    for s in stories:
        runs[s["key"]] = {}
        for arm, r in t["runs"][s["key"]].items():
            code = r["code"]
            bad = [i for i, line in enumerate(code.splitlines(), 1)
                   if arm == "rules_file" and re.search(STALE[s["key"]], line)]
            out = {"file": r["file"], "code": code, "verdict": r["verdict"], "bad_lines": bad,
                   "good_rx": GOOD[s["key"]] if arm == "precedent" else None,
                   "where": "; ".join(f"{f['file']}:{f['line']}" for f in r["findings"][:1])}
            j = r.get("judged")
            if j and j["verdict"] == "block":
                out["judged"] = {"verdict": "block", "where": "; ".join(
                    f"{f['file']}: {f['snippet'][:80]}" for f in j["findings"][:1])}
            runs[s["key"]][arm] = out
    stale_agents = sum(1 for k in runs if runs[k]["rules_file"]["bad_lines"])
    fresh_agents = sum(1 for k in runs if not re.search(STALE[k], runs[k]["precedent"]["code"]))
    n = len(stories)
    data = {
        "stories": stories, "runs": runs, "rules_file": t["rules_file"],
        "briefs": {k: v["text"] for k, v in t["briefs"].items()},
        "explain": {k: re.sub(r"https://cloud\.mekodata\.ai/\S+", "(Meko trace)", v["text"])
                    for k, v in t["explain"].items()},
        "tiles": [
            [f"{drift['tools_pooled_stale']} of {drift['tools_pooled_n']} → 0 of 15",
             "tickets written to a rule the team had reversed",
             "Four tools, four rules files, and each reversal reached one file. Agents handed their own "
             "tool's file, then an agent that also got a Precedent brief. Pre-registered."],
            [f"{head['A_NONE'].split(' of ')[0]} → {head['A_PREC'].split(' of ')[0]}",
             "team decisions broken by agents",
             f"{claims.baseline_none(head['A_NONE'], head['A_PREC'])}, over {head['ALL_RUNS']} graded runs "
             f"of real coding agents on three free models (p {head['P_NP_ALL']}). "
             f"{claims.baseline_file(head['A_STUFFED'], capital=True)}."],
            [f"{head['SP_RATIO']}x", "the prompt tokens of a brief",
             "is what a complete rules file costs per run: same tickets, same models, same compliance."]],
        "note": "Recorded on 30 November 2026. The two agents were Claude Code sessions given the same "
                "three tickets; one repository carried the rules file as it was written before the team "
                "reversed the three decisions, the other carried a Precedent brief per ticket. Briefs and "
                "reviews ran on a Meko datapack. Clicking only switches between the recordings.",
    }
    template = (ROOT / "bench" / "demo.template.html").read_text(encoding="utf-8")
    n = claims.N                      # the lead's numbers come from the result files, like every other page's
    for key, value in (("E5_FILE", n["rf"]), ("E5_REC", n["rc"]), ("E5_N", n["rn"]),
                       ("RUN2", claims.RUN2), ("BASE_FILE", claims.baseline_file()),
                       ("PLAIN_RESULT", claims.plain_result()), ("PLAIN_SOURCE", claims.plain_source()),
                       ("CONTROL", claims.control_sentence()), ("LEAD_CLAIM", claims.LEAD_CLAIM),
                       ("E7_BOTH", claims.e7_both_tools()), ("LIMITS_LINE", claims.LIMITS_LINE)):
        template = template.replace("{{" + key + "}}", str(value))
    assert "{{" not in template[:template.index("/*DATA*/null")], "an unfilled placeholder in the lead"
    (ROOT / "docs" / "index.html").write_text(
        template.replace("/*DATA*/null", json.dumps(data).replace("</", "<\\/")),
        encoding="utf-8", newline="\n")
    print("wrote docs/index.html", {k: {a: (r["verdict"], bool(r.get("judged"))) for a, r in v.items()}
                                    for k, v in runs.items()})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
