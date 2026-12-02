"""Build docs/recall.html: the receipt for the person who changed a rule.

When a team reverses a rule, Precedent issues a recall. This page shows, for
every recall on record: what changed and why, which agent sessions were told
(and whether the notice reached them and was acknowledged), which open changes
were stopped, and which lines had already shipped.

The page is static and carries no script. Its data is read once from the same
stores as bench/tracepage.py (one per project in ``tracepage.PROJECTS``); a
project with no recall is left out.

    python -m bench.recallpage                # writes docs/recall.html and docs/recall.json
"""
from __future__ import annotations

import argparse
import html
import json
import os
import re
from pathlib import Path

from .tracepage import PROJECTS, short_rule

ROOT = Path(__file__).resolve().parent.parent
HEADLINE = "Change a rule once; every agent, open change and shipped line is accounted for."
# words the reader of this page should never have to learn ("ledgerline" is the demo's name)
INTERNAL_WORDS = ("datapack", "ledger", "schema", "supersede")


def plain(text: str | None) -> str:
    """Recorded text, with the tool's own verb for a reversal put in plain words."""
    return re.sub(r"\b([Ss])upersede(s|d)?\b",
                  lambda m: ("R" if m.group(1) == "S" else "r") + "eplace" + (m.group(2) or ""),
                  text or "")


def when_words(ts: str | None) -> str:
    return (ts or "")[:16].replace("T", " ") + " UTC" if ts else "an unrecorded time"


def collect(schema: str | None, label: str, datapack: str = "", about: str = "") -> dict | None:
    """Every recall in one project's store, newest first; None when there is none."""
    from precedent.cli import build
    from precedent.meko import load_env

    if schema:
        os.environ["PRECEDENT_LEDGER_SCHEMA"] = schema
    else:
        os.environ.pop("PRECEDENT_LEDGER_SCHEMA", None)
    load_env(os.environ.get("PRECEDENT_ENV"))
    p = build(argparse.Namespace(offline=False, agent="precedent:reviewer"))
    try:
        recalls = gather(p)
    except Exception:
        return None
    finally:
        try:
            p.ledger.close()
        except Exception:
            pass
    return {"label": label, "about": about, "recalls": recalls} if recalls else None


def gather(p) -> list[dict]:
    """The recalls of one Precedent instance as plain dictionaries (also used by the tests)."""
    led = p.ledger
    rows = led.execute("SELECT * FROM recalls ORDER BY created_at DESC")
    if not rows:
        return []
    items = led.execute("SELECT * FROM recall_items ORDER BY created_at")
    delivered = {e["ref"]: e["created_at"] for e in led.execute(
        "SELECT ref, created_at FROM events WHERE kind = 'recall_delivered' ORDER BY created_at DESC")}
    acks = led.execute("SELECT ref, agent, created_at FROM events WHERE kind = 'recall_acked'"
                       " ORDER BY created_at")
    out = []
    for r in rows:
        old, new = led.decision(r["old_id"]), led.decision(r["new_id"])
        if not old or not new:
            continue
        who, when = p._reversal(old["id"], new)
        mine = [i for i in items if i["recall_id"] == r["id"]]
        sessions = []
        for i in (x for x in mine if x["kind"] == "session"):
            ack = next((a["created_at"] for a in acks if a["agent"] == i["agent"]
                        and a["ref"] in (r["id"], i["agent"]) and a["created_at"] >= r["created_at"]),
                       None) if i["state"] == "fixed" else None
            sessions.append({"agent": i["agent"], "session": i["ref"],
                             "delivered_at": delivered.get(i["id"]),
                             "acknowledged": i["state"] == "fixed", "acknowledged_at": ack})
        changes = [x for x in mine if x["kind"] == "change"]
        out.append({
            "id": r["id"], "issued_at": r["created_at"], "issued_by": r["issued_by"],
            "old": {"id": old["id"], "title": old["title"], "rule": short_rule(old["rule"])},
            "new": {"id": new["id"], "title": new["title"], "rule": short_rule(new["rule"])},
            "reason": new.get("origin") or "", "reversed_by": who, "reversed_at": when,
            "sessions": sessions,
            "stopped": [{"change": x["ref"], "author": x["agent"], "file": x["file"],
                         "line": x["line"], "code": x["snippet"]}
                        for x in changes if x["state"] == "blocked"],
            "unchecked": [{"change": x["ref"], "author": x["agent"]}
                          for x in changes if x["state"] == "open"],
            "shipped": [{"file": x["file"], "line": x["line"], "code": x["snippet"],
                         "fixed": x["state"] == "fixed"} for x in mine if x["kind"] == "shipped"],
        })
    return out


def counts(r: dict) -> dict:
    return {"sessions": len(r["sessions"]),
            "changes": len({x["change"] for x in r["stopped"]}),
            "lines": len(r["shipped"])}


def _n(n: int, one: str, many: str | None = None) -> str:
    return f"{n} {one if n == 1 else (many or one + 's')}"


def summary(r: dict) -> str:
    c = counts(r)
    return (f"{_n(c['sessions'], 'agent session')} told, {_n(c['changes'], 'open change')} stopped, "
            f"{_n(c['lines'], 'shipped line')} listed")


def render_top(projects: list[dict]) -> str:
    e = html.escape
    every = [(r, p) for p in projects for r in p["recalls"]]
    if not every:
        return '<p class="big">No rule has been reversed yet.</p>'
    r, p = max(every, key=lambda x: x[0]["issued_at"])
    c = counts(r)
    total = c["sessions"] + c["changes"] + c["lines"]
    return (f'<p class="big"><b>{total}</b> {"piece" if total == 1 else "pieces"} of work accounted '
            f'for in the most recent rule change: {e(summary(r))}. '
            f'<span class="mute">{e(r["old"]["id"])} &rarr; {e(r["new"]["id"])}, '
            f'{e(p["label"])}, {e(when_words(r["issued_at"]))}.</span></p>')


def render_recall(r: dict, project: str) -> str:
    e = html.escape
    old, new = r["old"], r["new"]
    h = [f'<section class="card" id="{e(r["id"])}">',
         f'<h3>{e(old["id"])} &rarr; {e(new["id"])} &middot; {e(plain(new["title"]))} '
         f'<span class="badge block">rule changed</span></h3>',
         f'<div class="mute small">{e(project)} &middot; receipt written {e(when_words(r["issued_at"]))}'
         f' &middot; {e(summary(r))}</div>',
         '<h4>What changed and why</h4>', '<div class="chain">',
         f'<div class="d"><b>Old rule &middot; {e(old["id"])} {e(plain(old["title"]))}</b> '
         f'<span class="badge superseded">no longer in force</span>'
         f'<div class="small">{e(plain(old["rule"]))}</div></div>',
         '<div class="arrow">&rarr;</div>',
         f'<div class="d"><b>New rule &middot; {e(new["id"])} {e(plain(new["title"]))}</b> '
         f'<span class="badge active">in force</span>'
         f'<div class="small">{e(plain(new["rule"]))}</div></div>', '</div>',
         '<div class="kv">',
         f'<div>Why</div><div>{e(plain(r["reason"])) or "No reason was recorded."}</div>',
         f'<div>Changed by</div><div>{e(r["reversed_by"] or "unknown")}</div>',
         f'<div>When</div><div>{e(when_words(r["reversed_at"]))}</div>', '</div>',
         '<h4>Who was told</h4>']
    if r["sessions"]:
        h.append('<p class="small mute">These agent sessions had been given the old rule. Each one '
                 'gets a notice with the new rule the next time it asks for anything.</p><ul class="rows">')
        for s in r["sessions"]:
            got = (f'<span class="badge active">notice delivered</span> {e(when_words(s["delivered_at"]))}'
                   if s["delivered_at"] else
                   '<span class="badge superseded">notice waiting</span> the agent has not called since')
            ack = ('<span class="badge active">acknowledged</span>'
                   + (f' {e(when_words(s["acknowledged_at"]))}' if s["acknowledged_at"] else '')
                   if s["acknowledged"] else '<span class="badge superseded">not yet acknowledged</span>')
            h.append(f'<li><b>{e(s["agent"] or "unknown agent")}</b> '
                     f'<span class="mute small">session {e(str(s["session"] or "")[:12])}</span><br>'
                     f'{got} &middot; {ack}</li>')
        h.append('</ul>')
    else:
        h.append('<p>No agent session had been given the old rule.</p>')
    h.append('<h4>What was stopped</h4>')
    if r["stopped"]:
        h.append('<p class="small mute">These open changes break the new rule. They are blocked '
                 'until they are fixed.</p>')
        for x in r["stopped"]:
            by = f' by {e(x["author"])}' if x["author"] else ''
            h.append(f'<div class="small"><b>{e(x["change"])}</b>{by} &middot; '
                     f'<code>{e(x["file"] or "")}:{x["line"]}</code></div><pre>{e(x["code"] or "")}</pre>')
    else:
        h.append('<p>No open change breaks the new rule.</p>')
    if r["unchecked"]:
        names = ", ".join(e(x["change"]) + (f' ({e(x["author"])})' if x["author"] else '')
                          for x in r["unchecked"])
        h.append(f'<p class="small"><span class="badge superseded">look again</span> '
                 f'{_n(len(r["unchecked"]), "change")} passed review while the old rule was in force '
                 f'and {"was" if len(r["unchecked"]) == 1 else "were"} not checked again here: {names}.</p>')
    h.append('<h4>What already shipped and where</h4>')
    if r["shipped"]:
        h.append('<p class="small mute">These lines on the main branch were written to the old rule '
                 'and break the new one.</p>')
        for x in r["shipped"]:
            h.append(f'<div class="small"><code>{e(x["file"] or "")}:{x["line"]}</code>'
                     + (' <span class="badge active">fixed</span>' if x["fixed"] else '')
                     + f'</div><pre>{e(x["code"] or "")}</pre>')
    else:
        h.append('<p>No line on the main branch breaks the new rule, or the main branch was not '
                 'given to check.</p>')
    h.append('</section>')
    return "\n".join(h)


def render_body(projects: list[dict]) -> str:
    every = sorted(((r, p) for p in projects for r in p["recalls"]),
                   key=lambda x: x[0]["issued_at"], reverse=True)
    if not every:
        return '<p class="mute">Nothing to show yet.</p>'
    return "\n".join(render_recall(r, p["label"]) for r, p in every)


def visible_text(page: str) -> str:
    """The words a reader sees: the page without its style block, tags and link targets."""
    page = re.sub(r"(?s)<style>.*?</style>|<title>.*?</title>|<!--.*?-->", " ", page)
    return html.unescape(re.sub(r"<[^>]+>", " ", page))


def internal_words(page: str) -> list[str]:
    text = visible_text(page).lower().replace("ledgerline", "")
    return [w for w in INTERNAL_WORDS if w in text]


def render(projects: list[dict]) -> str:
    template = (ROOT / "bench" / "recall.template.html").read_text(encoding="utf-8")
    from bench import claims          # pull request #6: one sentence, one wording, with the two links
    p6 = claims.N["pr6"]
    pr6 = (f'{html.escape(claims.pr6_sentence(capital=True))} ({html.escape(p6["day"])}): '
           f'<a href="{p6["run"]}">the run that posted the red status</a> · '
           f'<a href="{p6["checks"]}">the pull request&rsquo;s checks tab</a>.')
    return (template.replace("<!--HEADLINE-->", html.escape(HEADLINE))
            .replace("<!--PR6-->", pr6)
            .replace("<!--TOP-->", render_top(projects))
            .replace("<!--RECALLS-->", render_body(projects)))


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", default=str(ROOT / "docs" / "recall.html"))
    ap.add_argument("--data", default=str(ROOT / "docs" / "recall.json"))
    args = ap.parse_args(argv)
    projects = [c for c in (collect(*x) for x in PROJECTS) if c]
    Path(args.data).write_text(json.dumps({"projects": projects}, indent=1), encoding="utf-8")
    page = render(projects)
    Path(args.out).write_text(page, encoding="utf-8", newline="\n")
    print("wrote", args.out, {p["label"]: len(p["recalls"]) for p in projects})
    bad = internal_words(page)
    if bad:
        print("WARNING: internal words in the visible text:", bad)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
