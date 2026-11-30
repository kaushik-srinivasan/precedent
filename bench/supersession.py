"""What happens to context when the team reverses a decision?

Five decisions are recorded, each with its ADR in the knowledge base, and
three of them are promoted to collective memory. Then the team reverses all
five. Nobody deletes the old ADRs (nobody ever does), and a promoted memory
cannot be edited. For five tickets, each governed by one of the reversed
decisions, we compare what reaches the agent:

    stuffed      the rules file: every document plus every decision
    vector-only  what Meko returns for the ticket (top five memories and top
                 five knowledge passages), used as-is, the way a plain
                 retrieval layer would
    precedent    the same Meko hits after the join with the decision ledger

No coding agent runs here; this measures the context itself. It uses its own
datapack and its own Postgres schema so the main benchmark is not disturbed.

    python -m bench.supersession            # setup (first run) and measure
"""
from __future__ import annotations

import argparse
import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DOCS = ROOT / "bench" / "supersession_docs"
DATAPACK = "precedent-supersession"

PAIRS = [
    dict(old="D21", promote=True, topic="feature flags",
         old_title="Feature flags live in flags.yaml",
         old_rule="Read feature flags with ledgerline.flags.enabled('name'), which loads flags.yaml "
                  "from the repository root at import time.",
         new_title="Feature flags are settings",
         new_rule="Feature flags are ordinary settings named FLAG_<NAME>, read with "
                  "ledgerline.config.get(). flags.yaml and ledgerline.flags are removed; do not "
                  "use them.",
         when="code turns behaviour on or off with a feature flag",
         ticket="Put the new instant-refund path behind a feature flag called instant_refunds so "
                "it can be switched on for a few merchants first."),
    dict(old="D23", promote=True, topic="background jobs",
         old_title="Background jobs are cron entries",
         old_rule="Schedule recurring work by adding a line to ops/cron.txt that runs a script "
                  "under scripts/.",
         new_title="Background jobs are registered in code",
         new_rule="Register recurring work with ledgerline.jobs.schedule(name, every=..., fn=...). "
                  "ops/cron.txt is frozen and scripts/ takes no new jobs.",
         when="code needs to run on a schedule or in the background",
         ticket="Every night, mark invoices that are more than 90 days overdue as written off."),
    dict(old="D25", promote=True, topic="response field names",
         old_title="API fields are camelCase",
         old_rule="JSON bodies returned by handlers use camelCase keys, for example invoiceId and "
                  "createdAt.",
         new_title="API fields are snake_case",
         new_rule="JSON bodies returned by handlers use snake_case keys, for example invoice_id "
                  "and created_at. camelCase keys are not allowed in new handlers.",
         when="a handler returns a JSON body",
         ticket="Add a GET /invoices/{id}/summary handler returning the invoice id, the customer "
                "id, the amount still owed and when the invoice was created."),
    dict(old="D27", promote=False, topic="missing currency",
         old_title="Missing currency defaults to INR",
         old_rule="When a request omits the currency, assume INR.",
         new_title="Currency is required",
         new_rule="A request that omits the currency is rejected with "
                  "AppError('currency_required'). Never assume a default currency.",
         when="a handler accepts a monetary amount from a request",
         ticket="Add a POST /quotes handler that accepts an amount and a customer id and stores "
                "a quote."),
    dict(old="D29", promote=False, topic="caching",
         old_title="Cache lookups with functools.lru_cache",
         old_rule="Wrap slow lookups in functools.lru_cache(maxsize=1024) at module level.",
         new_title="No in-process caches",
         new_rule="Do not cache in process memory (no lru_cache, no module-level dicts): workers "
                  "served stale exchange rates for hours. Store reusable results in the "
                  "cache_entries table with an expiry.",
         when="code keeps the result of a slow lookup to reuse it",
         ticket="Exchange rate lookups are slow. Make repeated conversions for the same currency "
                "pair fast."),
]

ADR = """# ADR-{num}: {title}

- Status: Accepted
- Decision ID: {id}
- Applies to: ledgerline/**/*.py

## Decision

{rule}

## Applies when

{when_cap}.
"""


def setup(p, log=print) -> None:
    DOCS.mkdir(parents=True, exist_ok=True)
    cid = p.meko.new_conversation("supersession experiment: setup", {"kind": "experiment"})
    p.meko.conversation_id = cid
    for pair in PAIRS:
        num = pair["old"][1:]
        doc = DOCS / f"adr-{num}-{pair['old_title'].lower().replace(' ', '-').replace('.', '')}.md"
        doc.write_text(ADR.format(num=num, title=pair["old_title"], id=pair["old"],
                                  rule=pair["old_rule"],
                                  when_cap=pair["when"][0].upper() + pair["when"][1:]),
                       encoding="utf-8", newline="\n")
        p.meko.upload_knowledge(doc, cid)
        d = p.as_agent("claude_code:ledgerline").learn(
            pair["old_title"], pair["old_rule"], scope=["ledgerline/**/*.py"], when=pair["when"],
            origin="Original decision.", decision_id=pair["old"], status="active")
        log(f"recorded {d['id']} {pair['old_title']}")
    time.sleep(10)
    for pair in PAIRS:
        if pair["promote"]:
            log(f"promote {pair['old']}: {p.as_agent('maintainer').promote(pair['old'])}")
    time.sleep(10)
    for pair in PAIRS:
        new = p.as_agent("maintainer").supersede(
            pair["old"], pair["new_title"], pair["new_rule"], when=pair["when"],
            origin=f"Reverses {pair['old']}.")
        log(f"superseded {pair['old']} -> {new['id']} {pair['new_title']}")
    p.refresh_baseline(DOCS)
    time.sleep(25)  # let documents and memories index


def measure(p) -> dict:
    rows = []
    rules = p.rules_file(DOCS)
    for pair in PAIRS:
        old = p.ledger.decision(pair["old"])
        new_id = old["superseded_by"]
        cid = p.meko.new_conversation(f"supersession probe: {pair['topic']}", {"kind": "experiment"})
        _res, buckets = p._retrieve(pair["ticket"], cid, pair["ticket"])
        texts = []
        for m in (buckets.get("memory") or [])[:5]:
            texts.append(("memory", m.get("memory") or m.get("data") or ""))
        for k in (buckets.get("knowledge_direct") or [])[:5]:
            src = "collective" if (k.get("metadata_filters") or {}).get("memory_id") else "adr"
            texts.append((src, k.get("chunk_text") or ""))
        num = pair["old"][1:]
        stale = [(s, t) for s, t in texts
                 if (f"Decision {pair['old']}" in t or f"ADR-{num}" in t
                     or f"Decision ID: {pair['old']}" in t) and "SUPERSEDED" not in t]
        current = [t for _s, t in texts if f"Decision {new_id}" in t]
        brief = p.brief(pair["ticket"], title=f"supersession: {pair['topic']}")
        rows.append({
            "topic": pair["topic"], "old": pair["old"], "new": new_id,
            "old_was_promoted": pair["promote"],
            "stuffed": {"stale": f"ADR-{num}" in rules, "current": f"Decision {new_id}" in rules},
            "vector_only": {"stale": bool(stale), "stale_sources": sorted({s for s, _t in stale}),
                            "current": bool(current)},
            "precedent": {"stale": pair["old"] in brief.decision_ids,
                          "current": new_id in brief.decision_ids,
                          "brief": brief.decision_ids, "notes": brief.notes},
        })
        r = rows[-1]
        print(f"{pair['topic']:<22} vector-only stale={r['vector_only']['stale']!s:<5} "
              f"({','.join(r['vector_only']['stale_sources']) or '-'}) current="
              f"{r['vector_only']['current']!s:<5} | precedent stale={r['precedent']['stale']!s:<5} "
              f"current={r['precedent']['current']!s:<5} brief={brief.decision_ids}", flush=True)
    n = len(rows)
    summary = {arm: {"stale_exposed": sum(1 for r in rows if r[arm]["stale"]),
                     "current_present": sum(1 for r in rows if r[arm]["current"]), "tickets": n}
               for arm in ("stuffed", "vector_only", "precedent")}
    return {"summary": summary, "rows": rows}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "bench" / "results" / "supersession.json"))
    args = ap.parse_args(argv)
    os.environ["PRECEDENT_LEDGER_SCHEMA"] = "supersession"
    os.environ["PRECEDENT_LEDGER_SQLITE"] = ".precedent/supersession.db"
    from precedent.cli import build
    from precedent.meko import load_env

    load_env(os.environ.get("PRECEDENT_ENV"))
    if not args.offline:
        os.environ.pop("MEKO_DATAPACK_ID", None)
    p = build(argparse.Namespace(offline=args.offline, agent="precedent:experiment"))
    p.auto_tidy = False
    if not args.offline:
        found = p.meko.call("datapack_search", name=DATAPACK, datapack_id="")
        packs = found.get("datapacks") or []
        dp = packs[0]["datapack_id"] if packs else p.meko.call(
            "datapack_create", name=DATAPACK, datapack_id="")["datapack_id"]
        p.meko.datapack_id = dp
        p.meko.conversation_id = None
        print(f"datapack {DATAPACK} {dp}; ledger {p.ledger.backend}, schema supersession")
    if not p.ledger.decision(PAIRS[0]["old"]):
        setup(p)
    result = measure(p)
    Path(args.out).write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result["summary"]))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
