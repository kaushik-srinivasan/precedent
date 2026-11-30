"""Benchmark: the same coding agent, the same tickets, three context arms.

    none       the agent sees only the repository
    stuffed    the complete standards corpus is placed in AGENTS.md (the
               "one big rules file" practice; an upper bound for stuffing)
    precedent  AGENTS.md holds only the brief Precedent retrieves from Meko

For every run the harness copies a clean workspace, runs the agent headless,
then grades the result: deterministic decision checks on the lines the agent
added (ground-truth applicability from bench/tasks.py), a hidden functional
test, and the pre-existing test suite. Token counts are the agent's own.

    python -m bench.run --agent opencode --model opencode/big-pickle --label main
"""
from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from precedent import checks
from precedent.agents import run_agent
from precedent.tokens import METHOD, count_tokens

from .tasks import BY_ID, FOOTER, TASKS

ROOT = Path(__file__).resolve().parent.parent
TEMPLATE = ROOT / "demo" / "ledgerline"
STANDARDS = ROOT / "demo" / "standards"
ARMS = ("none", "stuffed", "precedent")
BASE_AGENTS_MD = ("# ledgerline\n\nA small invoicing service. Python 3, standard library only.\n"
                  "Run the tests with `python -m pytest -q`.\n")


def load_decisions() -> list[dict]:
    return json.loads((STANDARDS / "decisions.json").read_text(encoding="utf-8"))


def prepare(run_dir: Path, context: str) -> dict[str, str]:
    if run_dir.exists():
        shutil.rmtree(run_dir)
    shutil.copytree(TEMPLATE, run_dir, ignore=shutil.ignore_patterns(
        "__pycache__", ".pytest_cache", "*.pyc"))
    agents_md = BASE_AGENTS_MD + ("\n" + context if context else "")
    (run_dir / "AGENTS.md").write_text(agents_md, encoding="utf-8", newline="\n")
    return checks.read_tree(run_dir)


def pytest_ok(run_dir: Path, target: str, timeout: int = 120) -> bool:
    try:
        proc = subprocess.run([sys.executable, "-m", "pytest", "-q", "-x", "-p",
                               "no:cacheprovider", target], cwd=run_dir, capture_output=True,
                              text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        return False
    return proc.returncode == 0


def grade(run_dir: Path, before: dict[str, str], task: dict, decisions: list[dict]) -> dict:
    after = checks.read_tree(run_dir)
    added = checks.added_lines(before, after)
    applicable = set(task["applicable"])
    hits = checks.violated_ids(decisions, added, applicable=applicable)
    anywhere = checks.violated_ids(decisions, added)
    regress = pytest_ok(run_dir, "tests")
    hidden = run_dir / "tests" / f"test_hidden_{task['id'].lower()}.py"
    hidden.write_text(task["test"].lstrip("\n"), encoding="utf-8", newline="\n")
    functional = pytest_ok(run_dir, hidden.relative_to(run_dir).as_posix())
    return {
        "applicable": sorted(applicable),
        "violated": sorted(hits),
        "violations": len(hits),
        "other_violated": sorted(set(anywhere) - applicable),
        "findings": [f.as_dict() for fs in hits.values() for f in fs][:20],
        "added_lines": len(added),
        "changed_files": sorted({p for p, _n, _t in added}),
        "functional_pass": functional,
        "suite_pass": regress,
    }


def context_for(arm: str, task: dict, precedent, agent_id: str) -> tuple[str, dict]:
    if arm == "none":
        return "", {}
    if arm == "stuffed":
        return precedent.rules_file(STANDARDS), {}
    brief = precedent.as_agent(agent_id).brief(task["prompt"], title=f"bench {task['id']}")
    return brief.text, {"brief_decisions": brief.decision_ids,
                        "match_quality": brief.match_quality,
                        "conversation_id": brief.conversation_id,
                        "recall": round(len(set(brief.decision_ids) & set(task["applicable"]))
                                        / len(task["applicable"]), 3)}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--agent", default="opencode")
    ap.add_argument("--model", required=True)
    ap.add_argument("--arms", default=",".join(ARMS))
    ap.add_argument("--tasks", default=",".join(t["id"] for t in TASKS))
    ap.add_argument("--label", default="main")
    ap.add_argument("--workdir", default=os.environ.get("PRECEDENT_BENCH_DIR",
                                                        str(ROOT / "bench" / "runs")))
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--no-trace", action="store_true")
    ap.add_argument("--force", action="store_true", help="re-run even if a result exists")
    ap.add_argument("--pause", type=int, default=0,
                    help="seconds to wait between runs (for per-minute token limits)")
    ap.add_argument("--max-failures", type=int, default=2,
                    help="stop after this many agent failures in a row")
    args = ap.parse_args(argv)

    from precedent.cli import build

    ns = argparse.Namespace(offline=args.offline, agent="precedent:bench")
    precedent = build(ns)
    decisions = load_decisions()
    out_path = ROOT / "bench" / "results" / f"{args.label}.jsonl"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    done = set()
    if out_path.is_file() and not args.force:
        for line in out_path.read_text(encoding="utf-8").splitlines():
            r = json.loads(line)
            if r.get("agent_ok"):
                done.add((r["agent"], r["model"], r["arm"], r["task"]))
    agent_id = f"{args.agent}:{args.model.split('/')[-1]}"
    env = {"OPENCODE_DISABLE_CLAUDE_CODE": "1"}
    failures = 0
    for tid in args.tasks.split(","):
        task = BY_ID[tid]
        for arm in args.arms.split(","):
            if (args.agent, args.model, arm, tid) in done:
                continue
            if failures >= args.max_failures:
                print("agent failures in a row (rate limit or outage?); stopping. "
                      "Re-run the same command later to fill the gaps.", flush=True)
                return 3
            context, extra = context_for(arm, task, precedent, agent_id)
            run_dir = Path(args.workdir) / args.label / args.model.replace("/", "_") / arm / tid
            before = prepare(run_dir, context)
            prompt = task["prompt"] + FOOTER
            res = run_agent(args.agent, prompt, run_dir, args.model, timeout=args.timeout, env=env)
            rec = {"label": args.label, "agent": args.agent, "model": args.model, "arm": arm,
                   "task": tid, "ts": round(time.time()), "context_tokens": count_tokens(context),
                   "token_method": METHOD, "agent_ok": res.ok, "agent_error": res.error[:200],
                   **{k: v for k, v in res.as_dict().items()
                      if k in ("input_tokens", "cache_read_tokens", "cache_write_tokens",
                               "output_tokens", "prompt_tokens", "steps", "seconds", "cost_usd")},
                   **extra}
            rec.update(grade(run_dir, before, task, decisions))
            failures = 0 if res.ok else failures + 1
            if args.pause:
                time.sleep(args.pause * (3 if not res.ok else 1))
            with out_path.open("a", encoding="utf-8") as fh:
                fh.write(json.dumps(rec) + "\n")
            if arm == "precedent" and not args.no_trace and extra.get("conversation_id"):
                try:
                    precedent.as_agent(agent_id).trace_run(
                        extra["conversation_id"], prompt, res.as_dict(),
                        label=f"Benchmark {tid}: violated {rec['violated'] or 'nothing'}.")
                except Exception as e:  # tracing must never break a measurement
                    print(f"  trace failed: {e}", flush=True)
            print(f"{tid} {arm:<9} ok={res.ok} viol={rec['violations']}/{len(task['applicable'])} "
                  f"{rec['violated']} func={rec['functional_pass']} ctx={rec['context_tokens']} "
                  f"prompt_tok={rec['prompt_tokens']} steps={rec['steps']} {rec['seconds']}s",
                  flush=True)
    if hasattr(precedent.meko, "s"):
        from precedent.cli import save_offline

        save_offline(precedent)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
