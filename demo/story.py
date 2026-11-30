"""Learn once, apply everywhere: the live demo, end to end, with real agents.

    python -m demo.story --model-a opencode/<model> --model-b opencode/<other model>

One feature (the invoice-paid webhook) goes from brief to code to review to
merge. Halfway through, a decision is recorded from a *different* coding
agent's session; the review agent enforces it minutes later and the next
agent to pick up the work follows it without being told. Everything is
written to the Meko datapack and the Postgres ledger; a JSON transcript of
what actually happened is saved for the docs and the demo video.
"""
from __future__ import annotations

import argparse
import json
import shutil
import time
from pathlib import Path

from bench.run import BASE_AGENTS_MD, STANDARDS, TEMPLATE
from bench.tasks import BY_ID, FOOTER
from precedent import checks
from precedent.agents import run_agent
from precedent.cli import build

ROOT = Path(__file__).resolve().parent.parent
TASK = BY_ID["T03"]
ENV = {"OPENCODE_DISABLE_CLAUDE_CODE": "1"}


def spec(decision_id: str) -> dict:
    for d in json.loads((STANDARDS / "decisions.json").read_text(encoding="utf-8")):
        if d["id"] == decision_id:
            return d
    raise KeyError(decision_id)


def implement(workdir: Path, name: str, brief_text: str, agent: str, model: str,
              timeout: int) -> tuple[dict, dict]:
    ws = workdir / name
    if ws.exists():
        shutil.rmtree(ws)
    shutil.copytree(TEMPLATE, ws, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    (ws / "AGENTS.md").write_text(BASE_AGENTS_MD + "\n" + brief_text, encoding="utf-8")
    res = run_agent(agent, TASK["prompt"] + FOOTER, ws, model, timeout=timeout, env=ENV)
    return checks.read_tree(ws), res.as_dict()


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--agent", default="opencode")
    ap.add_argument("--model-a", required=True)
    ap.add_argument("--model-b", required=True)
    ap.add_argument("--workdir", default=str(ROOT / "bench" / "runs" / "story"))
    ap.add_argument("--out", default=str(ROOT / "demo" / "transcripts" / "story.json"))
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--offline", action="store_true")
    args = ap.parse_args(argv)

    p = build(argparse.Namespace(offline=args.offline, agent="precedent:reviewer"))
    workdir = Path(args.workdir)
    base = checks.read_tree(TEMPLATE)
    a_id = f"{args.agent}-{args.model_a.split('/')[-1].split('-')[0]}:ledgerline"
    b_id = f"{args.agent}-{args.model_b.split('/')[-1].split('-')[0]}:ledgerline"
    steps: list[dict] = []

    def record(title: str, who: str, data: dict) -> None:
        steps.append({"n": len(steps) + 1, "title": title, "agent": who, "ts": round(time.time()),
                      **data})
        print(f"[{len(steps)}] {title}  ({who})", flush=True)
        for k in ("decisions", "verdict", "violated", "outcome"):
            if k in data:
                print(f"      {k}: {data[k]}", flush=True)

    # 1-3: the first agent builds the feature with what the team knows today
    b1 = p.as_agent(a_id).brief(TASK["prompt"], title="PR-101 brief: invoice-paid webhook")
    record("Agent A asks for precedent before coding", a_id,
           {"decisions": b1.decision_ids, "tokens": b1.tokens, "baseline_tokens": b1.baseline_tokens,
            "match_quality": b1.match_quality, "text": b1.text, "trace": b1.conversation_id})
    pr101, run1 = implement(workdir, "PR-101", b1.text, args.agent, args.model_a, args.timeout)
    p.as_agent(a_id).trace_run(b1.conversation_id, TASK["prompt"], run1, label="PR-101.")
    record("Agent A implements the webhook (PR-101)", a_id,
           {"run": {k: run1[k] for k in ("model", "steps", "seconds", "prompt_tokens",
                                         "output_tokens", "ok")},
            "code": pr101.get("ledgerline/webhooks.py", "")})
    r1 = p.review(base, pr101, "PR-101", author_agent=a_id)
    record("Review agent checks PR-101 against team memory", "precedent:reviewer",
           {"verdict": r1.verdict, "violated": sorted({f["decision_id"] for f in r1.findings}),
            "surfaced": r1.surfaced, "artifact": r1.artifact_hash, "trace": r1.conversation_id})

    # 4: meanwhile, a decision is made in ANOTHER tool's session
    d12 = spec("D12")
    learned = p.as_agent("claude_code:ledgerline").learn(
        d12["title"], d12["rule"], scope=d12["scope"], ban=d12["ban"], require=d12["require"],
        trigger=d12["trigger"], origin=d12["origin"], decision_id="D12", when=d12.get("when", ""))
    record("A decision is recorded from a Claude Code session", "claude_code:ledgerline",
           {"decision": learned["id"], "status": learned["status"], "title": learned["title"],
            "rule": d12["rule"], "memory_id": learned["memory_id"],
            "trace": learned["conversation_id"]})
    time.sleep(8)  # let the new memory index

    # 5: the reviewer enforces it immediately
    r2 = p.review(base, pr101, "PR-101 (re-review)", author_agent=a_id)
    record("Re-review of PR-101: the new decision is already enforced", "precedent:reviewer",
           {"verdict": r2.verdict, "violated": sorted({f["decision_id"] for f in r2.findings}),
            "findings": [f for f in r2.findings if f["decision_id"] == "D12"][:2],
            "report": r2.report, "artifact": r2.artifact_hash, "trace": r2.conversation_id})

    # 6-7: a different agent picks the work up and follows it without being told
    b2 = p.as_agent(b_id).brief(TASK["prompt"], title="PR-102 brief: invoice-paid webhook")
    record("Agent B asks for precedent: the Claude Code decision is in the brief", b_id,
           {"decisions": b2.decision_ids, "tokens": b2.tokens, "match_quality": b2.match_quality,
            "text": b2.text, "trace": b2.conversation_id})
    pr102, run2 = implement(workdir, "PR-102", b2.text, args.agent, args.model_b, args.timeout)
    p.as_agent(b_id).trace_run(b2.conversation_id, TASK["prompt"], run2, label="PR-102.")
    record("Agent B implements the webhook (PR-102)", b_id,
           {"run": {k: run2[k] for k in ("model", "steps", "seconds", "prompt_tokens",
                                         "output_tokens", "ok")},
            "code": pr102.get("ledgerline/webhooks.py", "")})
    r3 = p.review(base, pr102, "PR-102", author_agent=b_id)
    record("Review agent checks PR-102", "precedent:reviewer",
           {"verdict": r3.verdict, "violated": sorted({f["decision_id"] for f in r3.findings}),
            "surfaced": r3.surfaced, "report": r3.report, "artifact": r3.artifact_hash,
            "trace": r3.conversation_id})

    # 8: the maintainer makes it law for the whole team
    prom = p.as_agent("maintainer").promote("D12")
    time.sleep(8)
    b3 = p.as_agent(a_id).brief(TASK["prompt"], title="after promotion: invoice-paid webhook")
    record("Maintainer promotes D12 to collective memory; briefs still carry it", "maintainer",
           {"promoted": prom, "decisions": b3.decision_ids,
            "status": p.ledger.decision("D12")["status"], "trace": b3.conversation_id})

    # 9: Meko's self-learning view of the same events
    try:
        gaps = p.gaps()
        weak = [r for r in gaps["searches"] if r.get("band") != "high"]
        record("Meko self-learning: searches that fell short", "precedent:reviewer",
               {"quality": gaps["quality"], "by_band": gaps["breakdown"].get("by_band"),
                "weak_searches": [{k: r.get(k) for k in ("id", "query", "band", "best_score",
                                                           "reason", "agent_id")} for r in weak[:6]]})
    except Exception as e:
        record("Meko self-learning", "precedent:reviewer", {"error": str(e)[:300]})

    record("Ledger metrics (SQL on the datapack's Postgres)", "precedent:reviewer",
           {"stats": p.stats()})
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({"task": TASK["prompt"], "agent_a": a_id, "agent_b": b_id,
                               "steps": steps}, indent=2, default=str), encoding="utf-8")
    print(f"transcript: {out}")
    if hasattr(p.meko, "s"):
        from precedent.cli import save_offline

        save_offline(p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
