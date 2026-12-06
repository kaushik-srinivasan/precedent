"""Build docs/trace.html: every blocked change, with the decision behind it and its trail.

The page is static. Its data is read once from the decision ledger (the
Postgres in the Meko datapack): the blocked reviews, their findings, and for
each decision involved its source, history, supersession chain and how often
it was broken. Each review also carries the id of its Meko conversation (the
decision trace) and the hash of its stored report.

    python -m bench.tracepage                 # ledgers: ledgerline, django, backstage
"""
from __future__ import annotations

import argparse
import json
import os
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PORTAL = "https://cloud.mekodata.ai/datapacks/{dp}/conversations/{cid}"
PROJECTS = [
    ("story", "The reversal story", "precedent-story",
     "Three decisions the team reversed. An agent working from the repository's rules file, which "
     "nobody had updated, wrote to the old rules; these are the reviews that stopped it. This is "
     "the story in the guided demo and the video."),
    # schema, label, datapack name, what the project is
    (None, "ledgerline", "precedent-ledgerline",
     "The demo service. Changes were written by coding agents (among them OpenCode with free models)."),
    ("django", "Django", "precedent-django-style",
     "Django's 60 latest commits reviewed against five rules quoted from its own coding-style guide."),
    ("supersession", "Reversed-decision test set", "precedent-supersession",
     "Fifteen ledgerline decisions that were deliberately reversed for the stale-rule experiments."),
    ("backstage", "Backstage", "precedent-backstage",
     "694 of Backstage's merged pull requests replayed against its own ADRs, in merge order, with "
     "ADR013 superseded by ADR014 at the time it really was. 13 were flagged. Read one by one, "
     "only backstage#26780 is a real break; the other 12 add default exports that Backstage's own "
     "loaders require, an exception its ADR003 never recorded."),
]


def short_rule(rule: str) -> str:
    """ADR text carries its code example along; the page shows the sentence before it."""
    cut = re.split(r"\s(?:Here is an example|Example:|A workaround exists)|\s``", rule, maxsplit=1)[0]
    return cut.strip()


def change_url(label: str, ref: str) -> str | None:
    m = re.match(r"PR-(\d+)$", ref)
    if label == "ledgerline" and m and int(m.group(1)) < 100:
        return f"https://github.com/kaushik-srinivasan/precedent/pull/{m.group(1)}"
    if ref.startswith("django@"):
        return f"https://github.com/django/django/commit/{ref[7:]}"
    if ref.startswith("backstage#"):
        return f"https://github.com/backstage/backstage/pull/{ref[10:]}"
    return None


def collect(schema: str | None, label: str, datapack: str, about: str) -> dict | None:
    from precedent.cli import build
    from precedent.meko import load_env

    if schema:
        os.environ["PRECEDENT_LEDGER_SCHEMA"] = schema
    else:
        os.environ.pop("PRECEDENT_LEDGER_SCHEMA", None)
    load_env(os.environ.get("PRECEDENT_ENV"))
    p = build(argparse.Namespace(offline=False, agent="precedent:reviewer"))
    led = p.ledger
    try:
        reviews = led.execute("SELECT * FROM reviews WHERE verdict = 'block' ORDER BY created_at")
    except Exception:
        return None
    packs = p.meko.call("datapack_search", name=datapack, datapack_id="").get("datapacks") or []
    dp = packs[0]["datapack_id"] if packs else ""

    def link(cid):
        return PORTAL.format(dp=dp, cid=str(cid).replace("-", "")) if cid and dp else None

    findings = led.execute("SELECT * FROM findings ORDER BY created_at")
    by_review: dict[str, list[dict]] = {}
    broken: dict[str, int] = {}
    for f in findings:
        by_review.setdefault(f["review_id"], []).append(f)
        broken[f["decision_id"]] = broken.get(f["decision_id"], 0) + 1
    passes = led.execute("SELECT COUNT(*) AS n FROM reviews WHERE verdict = 'pass'")[0]["n"]
    hist = ROOT / "bench" / "results" / "history-backstage.json"
    if label == "Backstage" and hist.is_file():   # only flagged pull requests were reviewed on Meko
        t = json.loads(hist.read_text("utf-8"))["summary"]["pull_requests"]
        passes = t["before"] + t["after"] - len(reviews)
    events = led.execute("SELECT kind, ref, agent, detail, created_at FROM events"
                         " WHERE kind <> 'resolved' ORDER BY created_at")
    decisions = {}
    for d in led.decisions(("active", "proposed", "superseded")):
        ev = [e for e in events if e["ref"] == d["id"]]
        trace = next((e["detail"] for e in ev if e["kind"] == "trace"), None)
        decisions[d["id"]] = {
            "id": d["id"], "title": d["title"], "rule": short_rule(d["rule"]), "status": d["status"],
            "origin": d.get("origin") or "", "when": d.get("when") or "",
            "recorded_by": d.get("created_by"), "recorded_at": (d.get("created_at") or "")[:16],
            "collective": bool(d.get("collective")), "superseded_by": d.get("superseded_by"),
            "replaces": [x["id"] for x in led.execute(
                "SELECT id FROM decisions WHERE superseded_by = ? ORDER BY id", (d["id"],))],
            "checks": {"ban": d["ban"], "require": d["require"], "scope": d["scope"]},
            "source_trace": link(trace), "broken": broken.get(d["id"], 0),
            "history": [{"when": e["created_at"][:16], "event": e["kind"], "by": e["agent"],
                         "detail": (e["detail"] or "")[:120] if e["kind"] == "superseded" else ""}
                        for e in ev if e["kind"] != "trace"],
        }
    blocks = []
    for r in reviews:
        fs = by_review.get(r["id"], [])
        surfaced = sorted({f["decision_id"] for f in fs if f.get("surfaced_by") == "meko"})
        blocks.append({
            "ref": r["change_ref"], "url": change_url(label, r["change_ref"]),
            "author": r["author_agent"], "reviewer": r["agent"], "when": r["created_at"][:16],
            "conversation": r["conversation_id"], "trace": link(r["conversation_id"]),
            "artifact": r["artifact_hash"], "surfaced_by_meko": surfaced,
            "findings": [{"decision": f["decision_id"], "file": f["file"],
                          # reviews of fetched diffs number lines within the added fragment
                          "line": f["line"] if label in ("ledgerline", "The reversal story") else None,
                          "code": f["snippet"], "kind": f["kind"], "via": f.get("surfaced_by")}
                         for f in fs]})
    used = {f["decision"] for b in blocks for f in b["findings"]}
    chain = set(used)
    for i in list(used):
        d = decisions.get(i) or {}
        chain.update(d.get("replaces") or [])
        if d.get("superseded_by"):
            chain.add(d["superseded_by"])
    chain.update(i for i, d in decisions.items() if d["superseded_by"] or d["replaces"])
    return {"label": label, "about": about, "datapack": datapack, "passes": passes,
            "blocks": blocks, "decisions": {i: decisions[i] for i in sorted(chain) if i in decisions}}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "docs" / "trace.html"))
    ap.add_argument("--data", default=str(ROOT / "docs" / "trace.json"))
    args = ap.parse_args(argv)
    projects = [c for c in (collect(*x) for x in PROJECTS) if c and (c["blocks"] or c["decisions"])]
    first = ["The reversal story", "ledgerline", "Backstage", "Django"]
    projects.sort(key=lambda c: first.index(c["label"]) if c["label"] in first else 9)
    data = {"projects": projects}
    # datapack ids are not published (redacted 2026-12-06); trace links keep their shape
    data = json.loads(re.sub(r"datapacks/[0-9a-f-]{36}", "datapacks/datapack-id-redacted", json.dumps(data)))
    Path(args.data).write_text(json.dumps(data, indent=1), encoding="utf-8")
    template = (ROOT / "bench" / "trace.template.html").read_text(encoding="utf-8")
    html = template.replace("/*DATA*/null", json.dumps(data).replace("</", "<\\/"))
    Path(args.out).write_text(html, encoding="utf-8", newline="\n")
    print("wrote", args.out, {p["label"]: len(p["blocks"]) for p in projects})
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
