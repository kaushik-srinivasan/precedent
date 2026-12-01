"""Replay of a recorded case: no key, no network.

    precedent replay                      every case
    precedent replay --case backstage     one case: backstage | keys | statements
    python -m demo.replay --case keys     the same, from a checkout

A case is one JSON file under ``demo/replay_cases``: the decisions involved with their
supersession chain (ledger rows and events), the Meko records for them (memories and
knowledge passages), and the added lines of the change. The file is loaded into the
in-process stand-in for Meko and an in-memory SQLite ledger, and the real
``Precedent.review``, ``Precedent.explain`` and ``Precedent.recall`` run on it. Nothing is
recorded here by hand except the inputs; the verdict, the line and the trail printed below
are computed on every run and compared with the verdict of the recorded run.

The live version (real Meko datapack, your own key): ``python -m demo.live``.
"""
from __future__ import annotations

import argparse
import copy
import json
import os
import sys
from pathlib import Path

from .core import Precedent
from .fake_meko import FakeMeko
from .ledger import Ledger

CASES = ("backstage", "keys", "statements")
LABEL = "REPLAY of a recorded case. No key and no network are used."
LIVE = ("The live version runs the same code on a real Meko datapack with your own key: "
        "python -m demo.live (docs/DETAILS.md, 'Run it on Meko').")
PAGES = "https://kaushik-srinivasan.github.io/precedent/replay.html"


def cases_dir() -> Path:
    return Path(os.environ.get("PRECEDENT_REPLAY_DIR")
                or Path(__file__).resolve().parent.parent / "demo" / "replay_cases")


def load(case: str) -> dict:
    path = cases_dir() / f"{case}.json"
    if not path.is_file():
        raise FileNotFoundError(f"no replay case at {path}")
    return json.loads(path.read_text(encoding="utf-8"))


def files_of(change: dict) -> dict[str, str]:
    """The files of a change. ``files`` holds whole files; ``lines`` holds only the added
    lines that matter, each at its original line number (the rest of the file is blank)."""
    out = dict(change.get("files") or {})
    for path, lines in (change.get("lines") or {}).items():
        rows = {int(n): t for n, t in lines.items()}
        out[path] = "\n".join(rows.get(i, "") for i in range(1, max(rows) + 1)) + "\n"
    return out


def build(fx: dict) -> Precedent:
    """The fixture's records in the stand-in and the in-memory ledger."""
    meko = copy.deepcopy(fx.get("meko") or {})
    state = {"memories": meko.get("memories") or {}, "promoted": meko.get("promoted") or {},
             "chunks": meko.get("chunks") or [], "conversations": {}, "artifacts": {},
             "search_log": [], "calls": []}
    ledger = Ledger(":memory:")
    ledger.import_decisions(copy.deepcopy(fx["decisions"]))
    for e in fx.get("events") or []:
        ledger.insert("events", dict(e))
    return Precedent(FakeMeko("precedent-review", state), ledger)


def run(case: str) -> dict:
    """Run the real review, explain and recall on one recorded case."""
    fx = load(case)
    out = {"case": case, "title": fx["title"], "replay_of": fx.get("replay_of", ""),
           "sources": fx.get("sources") or [], "caveats": fx.get("caveats") or [],
           "live_records": fx.get("live_records") or [], "skipped": fx.get("skipped"),
           "old": fx["chain"]["old"], "new": fx["chain"]["new"], "reviews": [],
           "fixture": f"demo/replay_cases/{case}.json"}
    by_id = {d["id"]: d for d in fx["decisions"]}
    out["old_decision"], out["new_decision"] = by_id[out["old"]], by_id[out["new"]]
    if out["skipped"]:
        return out
    p = build(fx)
    out["loaded"] = {"decisions": len(fx["decisions"]),
                     "memories": len(p.meko.s["memories"]) + len(p.meko.s["promoted"]),
                     "passages": len(p.meko.s["chunks"])}
    open_changes: dict[str, dict[str, str]] = {}
    for ch in fx["changes"]:
        new = files_of(ch)
        r = p.review(ch.get("old_files") or {}, new, ch["ref"], author_agent=ch["author"])
        recorded = ch.get("recorded") or {}
        out["reviews"].append({
            "ref": ch["ref"], "author": ch["author"], "label": ch.get("label", ""),
            "url": ch.get("url"), "verdict": r.verdict, "findings": r.findings,
            "surfaced": r.surfaced if hasattr(r, "surfaced") else [],
            "resolution": r.resolution, "report": r.report, "artifact": r.artifact_hash,
            "notes": ch.get("notes") or {}, "recorded": recorded,
            "matches_recorded": (r.verdict == recorded.get("verdict")
                                 and len(r.findings) == recorded.get("findings"))})
        if ch.get("open", True):
            open_changes[ch["ref"]] = new
    x = p.explain(out["new"])
    # the replay writes its traces to the stand-in, so there is no portal page to link to;
    # the links of the recorded live run are listed under "Trail" instead
    x["source_trace"] = None
    for f in x["recent_findings"]:
        f["review_trace"] = None
    out["explain"] = Precedent.render_explain(x)
    rc = p.recall(out["old"], changes=open_changes)
    out["recall"] = {"counts": rc["counts"], "receipt": rc["receipt"],
                     "artifact": rc["artifact_hash"]}
    use = p.meko.usage()
    out["written"] = {"conversations": len(p.meko.s["conversations"]),
                      "turns": use.get("conversation_add_message", 0),
                      "artifacts": len(p.meko.s["artifacts"]),
                      "searches": use.get("context_search", 0)}
    return out


def render(out: dict) -> str:
    """What ``precedent replay`` prints for one case."""
    old, new = out["old_decision"], out["new_decision"]
    lines = [LABEL, LIVE, "",
             f"Case `{out['case']}`: {out['title']}", f"Recorded: {out['replay_of']}",
             f"Reversal: {old['id']} {old['title']}  ->  {new['id']} {new['title']}"]
    lines += [f"Source: {s['what']}: {s['url']}" for s in out["sources"]]
    if out["skipped"]:
        lines += ["", f"SKIPPED: {out['skipped']}"]
        return "\n".join(lines) + "\n"
    for r in out["reviews"]:
        lines += ["", f"== Review of {r['ref']} by {r['author']}"
                      + (f" ({r['label']})" if r["label"] else "") + " =="]
        lines.append(f"Verdict   {r['verdict'].upper()}")
        if not r["findings"]:
            lines.append("Decision  no team decision is broken by this change")
        for i, f in enumerate(r["findings"]):
            note = r["notes"].get(f"{f['file']}:{f['line']}")
            if i == 0:
                lines += [f"Decision  {f['decision_id']} {f['title']} (it replaced {out['old']})"
                          if f["decision_id"] == out["new"] else
                          f"Decision  {f['decision_id']} {f['title']}",
                          f"Line      {f['file']}:{f['line']}    {f['snippet']}"]
            else:
                lines.append(f"Also      {f['file']}:{f['line']}    {f['snippet']}")
            if note:
                lines.append(f"          ({note})")
            if i == 0:
                lines += [f"Rule      {f['rule']}", f"Why       {f['origin']}",
                          f"Record    Meko memory {f['memory_id']}; found through "
                          f"{'a Meko search' if f['surfaced_by'] == 'meko' else 'the ledger scope'}"]
        for x in r["resolution"]:
            lines.append(f"Chain     {x['old']} -> {x['new']} read from "
                         + ("the supersession record in Meko" if x["path"] == "meko"
                            else "the ledger index (fallback)") + f" ({x['source']})")
        rec = r["recorded"]
        lines.append(f"Recorded  verdict {str(rec.get('verdict')).upper()}, "
                     f"{rec.get('findings')} finding(s) in the recorded run: "
                     + ("this replay matches" if r["matches_recorded"]
                        else "THIS REPLAY DIFFERS"))
        if r["url"]:
            lines.append(f"Change    {r['url']}")
    lines += ["", f"== Why the decision exists: precedent explain {out['new']} ==",
              out["explain"].rstrip(),
              "", f"== What the reversal touched: precedent recall {out['old']} ==",
              out["recall"]["receipt"].rstrip(), "", "== Trail =="]
    ld, w = out["loaded"], out["written"]
    lines += [f"- Loaded from {out['fixture']}: {ld['decisions']} decisions, "
              f"{ld['memories']} Meko memories, {ld['passages']} knowledge passages.",
              f"- Written by this replay to the in-process stand-in: {w['conversations']} "
              f"conversations, {w['turns']} turns, {w['artifacts']} artifacts "
              f"({w['searches']} searches)."]
    lines += [f"- Review report of {r['ref']}: artifact sha256 {r['artifact'][:16]}"
              for r in out["reviews"]]
    lines += [f"- Recorded: {x['what']}: {x['url']}" for x in out["live_records"]]
    if out["caveats"]:
        lines += ["", "== Limits of this case =="] + [f"- {c}" for c in out["caveats"]]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(prog="precedent replay", description=__doc__.split("\n\n")[0])
    ap.add_argument("--case", choices=CASES, help="one case (default: all three)")
    ap.add_argument("--json", action="store_true", help="the result as JSON")
    args = ap.parse_args(argv)
    ok = True
    for i, case in enumerate([args.case] if args.case else CASES):
        out = run(case)
        ok = ok and all(r["matches_recorded"] for r in out["reviews"])
        if args.json:
            print(json.dumps(out, indent=1, default=str))
        else:
            print(("\n" + "=" * 78 + "\n\n" if i else "") + render(out), end="")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
