"""Out-of-sample retrieval check.

Ten tickets written AFTER retrieval was tuned, and never used to tune it.
No coding agent is involved: for each ticket we ask Precedent for a brief and
compare the decisions it returns with the decisions that truly apply. This
answers one question only: does the brief find the right decisions on tickets
it was not tuned on?

    python -m bench.heldout            # writes bench/results/heldout.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
from statistics import mean

from precedent.cli import build

ROOT = Path(__file__).resolve().parent.parent

HELDOUT = [
    dict(id="H01", applicable=["D03", "D04", "D07", "D09", "D15"],
         prompt="Create `ledgerline/credits.py` with a handler `apply_credit(request)` for "
                "`POST /credits`. The body has `invoice_id` and `amount_minor`. A credit note "
                "reduces what is still owed on the invoice and may not exceed it. Store credit "
                "notes in a new `credit_notes` table and respond 201 with `id`, `invoice_id`, "
                "`amount_minor` and `created_at`."),
    dict(id="H02", applicable=["D01"],
         prompt="Create `ledgerline/tax.py` with `gst_for(amount: Money, rate_percent: str) -> "
                "Money`. The rate arrives as a decimal string such as `18` or `12.5` and the "
                "function returns the tax due on the amount."),
    dict(id="H03", applicable=["D02", "D05", "D06", "D07"],
         prompt="Create `ledgerline/reminders.py` with `send_overdue_reminders(gateway_url: str) "
                "-> int`. Find every open invoice whose due date has passed, POST one reminder "
                "per invoice to the SMS gateway, record what was sent, and return how many "
                "reminders went out."),
    dict(id="H04", applicable=["D07", "D08"],
         prompt="Add a handler `list_customers(request)` for `GET /customers` that supports a "
                "`name_prefix` search and lets a client walk through all matching customers a "
                "screenful at a time."),
    dict(id="H05", applicable=["D01", "D03", "D11"],
         prompt="Create `ledgerline/payouts.py` with `distribute_payout(total: Money, "
                "merchant_ids: list[str]) -> list[dict]`. The payout is shared evenly between "
                "the merchants; return one payout record per merchant with its own `id` and "
                "`amount_minor`."),
    dict(id="H06", applicable=["D05", "D12", "D15"],
         prompt="Create `ledgerline/events.py` with `emit_refund_created(refund: dict, url: str) "
                "-> dict`, which tells the merchant's endpoint that a refund was created. The "
                "event carries the refund id, the amount and `occurred_at`."),
    dict(id="H07", applicable=["D14"],
         prompt="Create `ledgerline/storage.py` with `bucket_settings() -> dict` returning the "
                "export bucket name and region this deployment was started with."),
    dict(id="H08", applicable=["D13"],
         prompt="Write `tests/test_http_retry.py` proving that `http.request_with_retry` tries "
                "again after a 503 and that the delay between attempts grows."),
    dict(id="H09", applicable=["D04", "D07", "D09", "D10"],
         prompt="Add a handler `update_customer_email(request)` for `PUT /customers/{id}/email`. "
                "Reject a malformed address, save the new one, and leave an audit trail of the "
                "change."),
    dict(id="H10", applicable=["D02", "D06", "D07"],
         prompt="Create `ledgerline/expiry.py` with `expire_stale_quotes() -> list[str]`. Quotes "
                "older than 30 days are marked expired in the existing `quotes` table; return "
                "their ids and note how many were expired."),
]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--offline", action="store_true")
    ap.add_argument("--out", default=str(ROOT / "bench" / "results" / "heldout.json"))
    args = ap.parse_args(argv)
    p = build(argparse.Namespace(offline=args.offline, agent="precedent:heldout"))
    rows = []
    for t in HELDOUT:
        b = p.brief(t["prompt"], title=f"held-out {t['id']}")
        got, want = set(b.decision_ids), set(t["applicable"])
        rows.append({"id": t["id"], "applicable": sorted(want), "brief": b.decision_ids,
                     "recall": round(len(got & want) / len(want), 3),
                     "precision": round(len(got & want) / len(got), 3) if got else 0.0,
                     "missed": sorted(want - got), "match_quality": b.match_quality,
                     "tokens": b.tokens})
        print(f"{t['id']} recall {rows[-1]['recall']:.2f} precision {rows[-1]['precision']:.2f} "
              f"missed {rows[-1]['missed']} brief {b.decision_ids}", flush=True)
    summary = {"tickets": len(rows), "recall": round(mean(r["recall"] for r in rows), 3),
               "precision": round(mean(r["precision"] for r in rows), 3),
               "full_recall_tickets": sum(1 for r in rows if r["recall"] == 1.0),
               "brief_tokens": round(mean(r["tokens"] for r in rows)), "rows": rows}
    Path(args.out).write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(f"held-out recall {summary['recall']:.2f}, precision {summary['precision']:.2f}, "
          f"{summary['full_recall_tickets']}/{len(rows)} tickets with every decision found")
    if hasattr(p.meko, "s"):
        from precedent.cli import save_offline

        save_offline(p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
