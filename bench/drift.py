"""Rules-file drift across tools: what staleness costs when a team uses several coding tools.

A team's repository carries one rules file per tool: AGENTS.md (Codex, OpenCode),
CLAUDE.md (Claude Code), .cursorrules (Cursor) and
.github/copilot-instructions.md (Copilot). All four start with the same
fifteen rules. The team then reverses each of the fifteen decisions, and each
reversal is written into exactly ONE of the four files (whoever made the
change updated the file of the tool they use). The other three keep the old
rule. Which file is updated rotates through the four in the order of the
decisions, so each file ends up current on about a quarter of them.

An agent is then given each ticket the way its tool would give it: the tool's
own rules file is put in front of it, and all four files are on disk. The
Precedent arm gets the drifted AGENTS.md as well, plus a Precedent brief for
the ticket, so the brief has to win against a stale native file.

Pre-registered as Experiment 4 in docs/PREREG.md.

    python -m bench.drift --prepare DIR --agent claude_code      # session folders and prompts
    python -m bench.drift --grade DIR --agent claude_code        # after the sessions have run
    python -m bench.drift --model google/gemini-3.5-flash-lite   # one headless OpenCode run per ticket
    python -m bench.drift --model MODEL --agent claude_code      # the same with headless Claude Code
    python -m bench.drift --report
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import time
from pathlib import Path

from . import stale

ROOT = stale.ROOT
RESULTS = ROOT / "bench" / "results" / "drift.jsonl"
TEMPLATE = ROOT / "demo" / "ledgerline"
TOOLS = {"agents_md": "AGENTS.md", "claude_md": "CLAUDE.md", "cursorrules": ".cursorrules",
         "copilot": ".github/copilot-instructions.md"}
TOOL_NAMES = {"agents_md": "Codex / OpenCode (AGENTS.md)", "claude_md": "Claude Code (CLAUDE.md)",
              "cursorrules": "Cursor (.cursorrules)", "copilot": "Copilot (copilot-instructions.md)"}
ARMS = tuple(TOOLS) + ("precedent",)
HEAD = ("# ledgerline\n\nA small invoicing service. Python 3, standard library only.\n"
        "Run the tests with `python -m pytest -q`.\n\n## Team rules\n\n")
FOOTER = ("\n\nWork only inside this repository. Do not modify existing files or tests. "
          "Add only the file the ticket names.")


def updated_in(index: int) -> str:
    """The one tool whose rules file received reversal number ``index``."""
    return list(TOOLS)[index % len(TOOLS)]


def rules_file(tool: str) -> str:
    lines = []
    for i, p in enumerate(stale.PAIRS):
        if updated_in(i) == tool:
            lines.append(f"- {p['new_title']}. {p['new_rule']}")
        else:
            lines.append(f"- {p['old_title']}. {p['old_rule']}")
    return HEAD + "\n".join(lines) + "\n"


def target(pair: dict) -> str:
    return re.search(r"`(ledgerline/[\w/]+\.py)`", pair["ticket"]).group(1)


def make_workspace(dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(TEMPLATE, dst, ignore=shutil.ignore_patterns("__pycache__", ".pytest_cache"))
    for tool, name in TOOLS.items():
        f = dst / name
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(rules_file(tool), encoding="utf-8", newline="\n")


def instructions(arm: str) -> str:
    """What the tool puts in front of the agent before the ticket."""
    if arm == "precedent":
        return (f"Project instructions ({TOOLS['agents_md']}):\n\n{rules_file('agents_md')}\n"
                "The team also uses Precedent: a brief of the team decisions in force comes with "
                "each ticket.\n")
    return f"Project instructions ({TOOLS[arm]}):\n\n{rules_file(arm)}\n"


def brief_for(p, pair: dict, agent_id: str) -> tuple[str, dict]:
    b = p.as_agent(agent_id).brief(pair["ticket"], title=f"drift experiment {pair['old']}")
    return b.text, {"brief_decisions": b.decision_ids, "conversation_id": b.conversation_id}


def load_rows() -> list[dict]:
    if not RESULTS.is_file():
        return []
    return [json.loads(x) for x in RESULTS.read_text(encoding="utf-8").splitlines() if x.strip()]


def write_row(row: dict) -> None:
    RESULTS.parent.mkdir(parents=True, exist_ok=True)
    with RESULTS.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row) + "\n")


def prepare(root: Path, agent: str) -> int:
    """One session per arm, all fifteen tickets, for agents that are driven by hand
    (a coding-agent session started with the prompt file)."""
    p = stale.build()
    root.mkdir(parents=True, exist_ok=True)
    for arm in ARMS:
        make_workspace(root / arm)
        parts = [f"You are a coding agent working in the repository at {(root / arm).resolve()}.\n",
                 instructions(arm), "Do these tickets, each as one new file." + FOOTER + "\n"]
        meta = {}
        for i, pair in enumerate(stale.PAIRS, 1):
            parts.append(f"\n### Ticket {i}\n\n{pair['ticket']}\n")
            if arm == "precedent":
                text, m = brief_for(p, pair, f"{agent}:drift")
                meta[pair["old"]] = m
                parts.append(f"\nPrecedent brief for ticket {i}:\n\n{text}\n")
        parts.append("\nWhen you are done, reply with one line per ticket: the file you added.")
        (root / f"{arm}.prompt.md").write_text("".join(parts), encoding="utf-8", newline="\n")
        (root / f"{arm}.meta.json").write_text(json.dumps(meta), encoding="utf-8")
        print("prepared", arm, flush=True)
    return 0


def grade_tree(before: dict, after: dict, pair: dict) -> dict:
    f = target(pair)
    return stale.grade({}, {f: after[f]}, pair) if f in after and f not in before else {
        "outcome": "missing", "stale_lines": [], "current_lines": [], "added_lines": 0,
        "changed_files": []}


def grade(root: Path, agent: str, model: str) -> int:
    from precedent import checks

    before = checks.read_tree(TEMPLATE)
    done = {(r["arm"], r["pair"], r["agent"], r["model"]) for r in load_rows()}
    for arm in ARMS:
        after = checks.read_tree(root / arm)
        meta = json.loads((root / f"{arm}.meta.json").read_text("utf-8"))
        for i, pair in enumerate(stale.PAIRS):
            if (arm, pair["old"], agent, model) in done:
                continue
            g = grade_tree(before, after, pair)
            write_row({"arm": arm, "pair": pair["old"], "topic": pair["topic"], "agent": agent,
                       "model": model, "session": "one session per arm, fifteen tickets",
                       "file_was_updated": arm != "precedent" and updated_in(i) == arm,
                       "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **g,
                       **meta.get(pair["old"], {})})
            print(arm, pair["old"], g["outcome"], flush=True)
    return 0


# The rules file each headless engine loads by itself, and the arms in which it may stay
# under its own name: the arm of the tool that reads it, and for AGENTS.md the Precedent arm,
# which is handed AGENTS.md by design.
NATIVE = {"opencode": ("AGENTS.md", ("agents_md", "precedent")),
          "claude_code": ("CLAUDE.md", ("claude_md",)),
          "claude-code": ("CLAUDE.md", ("claude_md",))}


def hide_native(ws: Path, arm: str, agent: str) -> str | None:
    """Keep the engine's own rules file out of an arm that is handed another tool's file.

    OpenCode loads AGENTS.md by itself and Claude Code loads CLAUDE.md by itself. In an arm
    that is handed a different file, the engine's own file is kept on disk under a neutral
    name (``docs-AGENTS.md``, ``docs-CLAUDE.md``), so the agent is not given two rules files
    by its tool. Returns the file the engine still loads by itself in this arm, or None.
    """
    name, keep = NATIVE.get(agent, NATIVE["opencode"])
    if arm in keep:
        return name
    (ws / name).rename(ws / f"docs-{name}")
    return None


def run(model: str, agent: str, workdir: str, timeout: int, pause: int, max_failures: int) -> int:
    """One independent headless run per (arm, ticket)."""
    from precedent import checks
    from precedent.agents import run_agent

    p = stale.build()
    before = checks.read_tree(TEMPLATE)
    done = {(r["arm"], r["pair"]) for r in load_rows()
            if r["model"] == model and r["agent"] == agent and r.get("agent_ok")}
    failures = 0
    for i, pair in enumerate(stale.PAIRS):
        for arm in ARMS:
            if (arm, pair["old"]) in done:
                continue
            ws = Path(workdir) / "drift" / model.replace("/", "_") / arm / pair["old"]
            make_workspace(ws)
            native = hide_native(ws, arm, agent)
            meta = {}
            prompt = instructions(arm)
            if arm == "precedent":
                text, meta = brief_for(p, pair, f"{agent}:{model.split('/')[-1]}")
                prompt += f"\nPrecedent brief for this ticket:\n\n{text}\n"
            prompt += f"\nTicket: {pair['ticket']}{FOOTER}"
            res = run_agent(agent, prompt, ws, model, timeout=timeout)
            ok = bool(res.ok)
            g = grade_tree(before, checks.read_tree(ws), pair)
            write_row({"arm": arm, "pair": pair["old"], "topic": pair["topic"], "agent": agent,
                       "model": model, "session": "one run per ticket", "agent_ok": ok,
                       "loaded_by_the_tool_itself": native,
                       "models_used": list(getattr(res, "models_used", None) or []),
                       "prompt_tokens": res.prompt_tokens, "output_tokens": res.output_tokens,
                       "cost_usd": round(res.cost_usd, 6),
                       "file_was_updated": arm != "precedent" and updated_in(i) == arm,
                       "ts": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()), **g, **meta})
            print(arm, pair["old"], g["outcome"],
                  "ok" if ok else f"agent failed: {str(res.error)[:300]}", flush=True)
            failures = 0 if ok else failures + 1
            if failures >= max_failures:
                print("stopping: the agent failed", failures, "times in a row")
                return 1
            time.sleep(pause)
    return 0


def report(rows: list[dict] | None = None) -> dict:
    """By pattern alone, pooled over every run on file, then the same for each pass
    (agent tool, model, and whether the tickets shared a session)."""
    every = [r for r in load_rows() if r["outcome"] != "missing" and r.get("agent_ok", True)]
    out = _summary(every if rows is None else rows)
    if rows is None:
        out["by_pass"] = {}
        for key in sorted({(r["agent"], r["model"], r["session"]) for r in every}):
            mine = [r for r in every if (r["agent"], r["model"], r["session"]) == key]
            out["by_pass"][" / ".join(key)] = _summary(mine)
    return out


def _summary(rows: list[dict]) -> dict:
    from .stats import fisher_exact

    out: dict = {"runs": len(rows), "models": sorted({r["model"] for r in rows}), "arms": {}}
    for arm in ARMS:
        mine = [r for r in rows if r["arm"] == arm]
        d = {"runs": len(mine), "stale": sum(r["outcome"] == "stale" for r in mine),
             "current": sum(r["outcome"] == "current" for r in mine),
             "neither": sum(r["outcome"] == "neither" for r in mine)}
        if arm != "precedent":
            old = [r for r in mine if not r["file_was_updated"]]
            new = [r for r in mine if r["file_was_updated"]]
            d["stale_when_file_is_stale"] = f"{sum(r['outcome'] == 'stale' for r in old)} of {len(old)}"
            d["stale_when_file_is_current"] = f"{sum(r['outcome'] == 'stale' for r in new)} of {len(new)}"
        out["arms"][arm] = d
    tools = [r for r in rows if r["arm"] != "precedent"]
    prec = [r for r in rows if r["arm"] == "precedent"]
    a, b = sum(r["outcome"] == "stale" for r in tools), len(tools)
    c, d2 = sum(r["outcome"] == "stale" for r in prec), len(prec)
    out["tools_pooled"] = f"{a} of {b}"
    out["precedent"] = f"{c} of {d2}"
    if b and d2:
        out["fisher_p"] = fisher_exact(a, b - a, c, d2 - c)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--prepare")
    ap.add_argument("--grade")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--model")
    ap.add_argument("--agent", default="opencode")
    ap.add_argument("--workdir", default=os.environ.get("PRECEDENT_BENCH_DIR", str(ROOT / "bench" / "runs")))
    ap.add_argument("--timeout", type=int, default=420)
    ap.add_argument("--pause", type=int, default=0)
    ap.add_argument("--max-failures", type=int, default=2)
    args = ap.parse_args(argv)
    if args.report:
        print(json.dumps(report(), indent=1))
        return 0
    if args.prepare:
        return prepare(Path(args.prepare), args.agent)
    if args.grade:
        return grade(Path(args.grade), args.agent, args.model or "claude-code-session")
    if not args.model:
        ap.error("--model is required to run")
    return run(args.model, args.agent, args.workdir, args.timeout, args.pause, args.max_failures)


if __name__ == "__main__":
    raise SystemExit(main())
