"""Fill docs/METRICS.md (and any {{PLACEHOLDER}} left in README.md and
docs/MEKO_USAGE.md) from the raw benchmark rows, the ledger and the story.

    python -m bench.finalize --label main
"""
from __future__ import annotations

import argparse
import json
import subprocess
import time
from pathlib import Path
from statistics import mean

from precedent.agents import find_opencode
from precedent.cli import build

from .report import ARM_NAME, ARM_ORDER, load, markdown, summarise

ROOT = Path(__file__).resolve().parent.parent
METERS = {"context_searches": 1000, "kb_searches": 1000, "memory_searches": 1000,
          "conversation_turns": 1000, "memory_adds": 10000}


def table(header: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def extra_values(p: dict, arm_name: dict, arm_order: list) -> dict:
    """Significance, held-out retrieval and the supersession experiment."""
    from .stats import compare

    arms = {a: (p[a]["violations"], p[a]["checks"]) for a in arm_order if a in p}
    st = compare(arms)
    stats_rows = [[arm_name[a], f"{k}/{n}", f"{100 * k / n:.0f}%",
                   f"{100 * st['ci'][a][0]:.0f}% to {100 * st['ci'][a][1]:.0f}%"]
                  for a, (k, n) in arms.items()]
    pvals = "; ".join(f"{arm_name[x.split(' vs ')[0]]} against {arm_name[x.split(' vs ')[1]]}: "
                      f"p = {v:.2f}" if v >= 0.01 else
                      f"{arm_name[x.split(' vs ')[0]]} against {arm_name[x.split(' vs ')[1]]}: "
                      f"p = {v:.3f}" for x, v in st["p"].items())
    p_np = st["p"].get("none vs precedent", 1.0)
    p_sp = st["p"].get("stuffed vs precedent", 1.0)
    note = (f"{pvals}. "
            + ("Against no shared context the difference is significant at the 5% level. "
               if p_np < 0.05 else
               "Against no shared context the difference is at the edge of significance, not "
               "past it. ")
            + ("Against the stuffed rules file it is significant as well."
               if p_sp < 0.05 else
               "Against the stuffed rules file it is not significant: on violations alone, "
               "this sample cannot separate Precedent from stuffing. What separates them is "
               "the token cost and the behaviour under reversed decisions, below."))
    out = {"STATS_TABLE": table(["Context arm", "Violated", "Share", "95% interval"], stats_rows),
           "STATS_NOTE": note}
    res = ROOT / "bench" / "results"
    ho = json.loads((res / "heldout.json").read_text("utf-8")) if (res / "heldout.json").is_file() else None
    if ho:
        misses = "; ".join(f"{r['id']} missed {', '.join(r['missed'])}" for r in ho["rows"] if r["missed"])
        out.update(HO_RECALL=f"{ho['recall']:.2f}", HO_PRECISION=f"{ho['precision']:.2f}",
                   HO_FULL=ho["full_recall_tickets"], HO_MISSES=misses)
    sup = json.loads((res / "supersession.json").read_text("utf-8")) if (res / "supersession.json").is_file() else None
    if sup:
        s = sup["summary"]
        names = {"stuffed": "Stuffed rules file", "vector_only": "Vector-only (Meko hits as-is)",
                 "precedent": "Precedent (Meko + ledger)"}
        out["SUP_TABLE"] = table(
            ["Context", "Stale rule handed to the agent", "Current rule present"],
            [[names[a], f"{s[a]['stale_exposed']} of {s[a]['tickets']}",
              f"{s[a]['current_present']} of {s[a]['tickets']}"] for a in names])
        src = sorted({x for r in sup["rows"] for x in r["vector_only"]["stale_sources"]})
        label = {"adr": "the old ADR passages", "collective": "the promoted (frozen) memories",
                 "memory": "private memories"}
        out["SUP_SOURCES"] = " and ".join(label.get(x, x) for x in src)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--label", default="main")
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--tests", type=int, default=0, help="number of tests, for the README")
    args = ap.parse_args(argv)

    rows = load(args.label)
    s = summarise(rows)
    p = s["pooled"]
    ok = [r for r in rows if r.get("agent_ok")]
    prec = [r for r in ok if r["arm"] == "precedent"]
    models = sorted({r["model"] for r in ok})
    titles = {d["id"]: d["title"] for d in json.loads(
        (ROOT / "demo/standards/decisions.json").read_text(encoding="utf-8"))}

    def unc(arm):
        return f"{round(mean(r['input_tokens'] for r in ok if r['arm'] == arm)):,}"

    precedent = build(argparse.Namespace(offline=args.offline, agent="precedent:reviewer"))
    led = precedent.ledger
    tok = led.token_summary()
    reviews = led.execute("SELECT verdict, COUNT(*) AS n FROM reviews GROUP BY verdict ORDER BY verdict")
    surfaced = led.execute("SELECT surfaced_by, COUNT(*) AS n FROM findings GROUP BY surfaced_by")
    repeat = [r for r in led.repeat_mistakes() if r["findings"]]
    use = precedent.meko.usage()

    version = ""
    exe = find_opencode()
    if exe:
        try:
            version = subprocess.run([exe, "--version"], capture_output=True, text=True,
                                     timeout=60).stdout.strip().splitlines()[-1]
        except Exception:
            version = ""

    story_rows = []
    sp = ROOT / "demo/transcripts/story.json"
    if sp.is_file():
        for st in json.loads(sp.read_text(encoding="utf-8"))["steps"]:
            what = []
            if "decisions" in st:
                what.append("brief: " + ", ".join(st["decisions"]))
            if "verdict" in st:
                what.append("**" + st["verdict"].upper() + "**"
                            + (" on " + ", ".join(st["violated"]) if st.get("violated") else ""))
            if "decision" in st:
                what.append(f"{st['decision']} recorded as {st['status']}")
            if "run" in st:
                what.append(f"{st['run']['steps']} steps, {st['run']['prompt_tokens']:,} prompt tokens")
            if "promoted" in st:
                what.append(f"promoted, collective memory: {st['promoted']['collective_memory']}")
            if what:
                story_rows.append([st["n"], st["title"], f"`{st['agent']}`", "; ".join(what)])

    quality: dict[str, int] = {}
    for r in prec:
        quality[r.get("match_quality", "?")] = quality.get(r.get("match_quality", "?"), 0) + 1
    precisions = [len(set(r["brief_decisions"]) & set(r["applicable"])) / len(r["brief_decisions"])
                  for r in prec if r.get("brief_decisions")]
    values = {
        "DATE": time.strftime("%d %B %Y"),
        "BASELINE": f"{led.get_meta('baseline_tokens', 0):,}",
        "CHECKS_PER_ARM": sum(len(r["applicable"]) for r in ok
                              if r["arm"] == "none" and r["model"] == models[0]),
        "CHECKS_POOLED": p["none"]["checks"],
        "OPENCODE_VERSION": version,
        "MODELS": " and ".join(f"`{m}`" for m in models),
        "N_MODELS": len(models),
        "RUNS": len(ok),
        "TOKEN_METHOD": s.get("token_method") or "",
        "RESULTS_TABLE": markdown(s).split("\n\n")[0],
        "DECISION_TABLE": table(["Decision", "Title"] + [ARM_NAME[a] for a in ARM_ORDER], [
            [d, titles.get(d, "")] + [f"{arms[a][0]}/{arms[a][1]}" if a in arms else "-"
                                      for a in ARM_ORDER]
            for d, arms in s["per_decision"].items()]),
        "POOLED_TABLE": table(
            ["Context arm", "Runs", "Decision checks violated", "Hidden test passed",
             "Context tokens", "Prompt tokens per run"],
            [[ARM_NAME[a], p[a]["runs"],
              f"{p[a]['violations']}/{p[a]['checks']} ({100 * p[a]['violation_rate']:.0f}%)",
              f"{100 * p[a]['functional_pass_rate']:.0f}%", f"{p[a]['context_tokens']:,}",
              f"{p[a]['prompt_tokens']:,}"] for a in ARM_ORDER if a in p]),
        "RECALL": f"{mean(r['recall'] for r in prec):.2f}" if prec else "n/a",
        "PRECISION": f"{mean(precisions):.2f}" if precisions else "n/a",
        "QUALITY": ", ".join(f"{k}: {v}" for k, v in sorted(quality.items())),
        "CTX_PREC": f"{p['precedent']['context_tokens']:,}",
        "CTX_STUFFED": f"{p['stuffed']['context_tokens']:,}",
        "PT_NONE": f"{p['none']['prompt_tokens']:,}",
        "PT_STUFFED": f"{p['stuffed']['prompt_tokens']:,}",
        "PT_PREC": f"{p['precedent']['prompt_tokens']:,}",
        "UI_NONE": unc("none"), "UI_STUFFED": unc("stuffed"), "UI_PREC": unc("precedent"),
        "S_NONE": p["none"]["seconds"], "S_STUFFED": p["stuffed"]["seconds"],
        "S_PREC": p["precedent"]["seconds"],
        "RATIO": round(p["stuffed"]["context_tokens"] / p["precedent"]["context_tokens"]),
        "PT_RATIO": f"{p['stuffed']['prompt_tokens'] / p['precedent']['prompt_tokens']:.1f}",
        "LEDGER_TOKENS": (f"`SELECT COUNT(*), SUM(context_tokens), SUM(baseline_tokens) FROM briefs` "
                          f"on {led.backend}: {tok['briefs']} briefs, {tok['tokens_sent']:,} tokens "
                          f"sent, {tok['tokens_if_stuffed']:,} if stuffed ({tok['saved_pct']}% saved)."),
        "STORY_TABLE": table(["#", "Step", "Agent", "Outcome"], story_rows),
        "REVIEW_STATS": (
            "From the ledger: " + ", ".join(f"{r['n']} reviews with verdict `{r['verdict']}`"
                                           for r in reviews) + ". Findings by how the decision "
            "reached the reviewer: " + (", ".join(f"{r['surfaced_by']}: {r['n']}" for r in surfaced)
                                        or "none") + ".\n\n"
            + table(["Decision", "Findings", "Reviews", "Agents", "Title"],
                    [[r["id"], r["findings"], r["reviews_hit"], r["agents"], r["title"]]
                     for r in repeat])),
        "QUOTA_TABLE": table(["Meter", "Used", "Free allowance"],
                             [[m, use.get(m, 0), f"{cap:,}"] for m, cap in METERS.items()]),
        "TESTS": args.tests or "40+",
        **extra_values(p, ARM_NAME, ARM_ORDER),
        "TICKETS_RUN": len({r["task"] for r in ok}),
        "ST_NONE": f"{mean(r['steps'] for r in ok if r['arm'] == 'none'):.1f}",
        "ST_STUFFED": f"{mean(r['steps'] for r in ok if r['arm'] == 'stuffed'):.1f}",
        "ST_PREC": f"{mean(r['steps'] for r in ok if r['arm'] == 'precedent'):.1f}",
        "PT_VS_NONE": f"{100 * (p['precedent']['prompt_tokens'] / p['none']['prompt_tokens'] - 1):.0f}",
        "TICKET_IDS": ", ".join(sorted({r["task"] for r in ok})),
        "DEEPSEEK_NOTE": (
            f"The tables therefore cover {len({r['task'] for r in ok})} of the 10 tickets "
            f"({', '.join(sorted({r['task'] for r in ok}))}), the ones that completed under all "
            "three arms on every model. One run that reached the limit after the agent had "
            "finished editing is kept and marked with a `note` in the raw rows; its workspace is "
            "graded as usual." if len({r["task"] for r in ok}) < 10 else
            "All ten tickets were completed once the allowance reset."),
    }
    template = (ROOT / "bench" / "METRICS.template.md").read_text(encoding="utf-8")
    targets = {ROOT / "docs" / "METRICS.md": template}
    for extra in (ROOT / "README.md", ROOT / "docs" / "MEKO_USAGE.md"):
        targets[extra] = extra.read_text(encoding="utf-8").replace("QUOTA_TABLE\n",
                                                                   "{{QUOTA_TABLE}}\n")
    for path, text in targets.items():
        for k, v in values.items():
            text = text.replace("{{" + k + "}}", str(v))
        path.write_text(text, encoding="utf-8", newline="\n")
        print("wrote", path.relative_to(ROOT))
    (ROOT / "docs" / "metrics.json").write_text(json.dumps(s, indent=2), encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
