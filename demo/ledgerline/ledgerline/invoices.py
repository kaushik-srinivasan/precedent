"""Invoices: create and fetch."""
from __future__ import annotations

from . import clock, db, ids, idempotency
from .errors import AppError, handler, ok
from .log import get_logger
from .money import Money

log = get_logger(__name__)


def _row_to_dict(row) -> dict:
    return {
        "id": row["id"],
        "customer_id": row["customer_id"],
        "amount_minor": row["amount_minor"],
        "currency": row["currency"],
        "status": row["status"],
        "due_at": row["due_at"],
        "created_at": row["created_at"],
    }


def get_invoice_record(invoice_id: str) -> dict:
    rows = db.query("SELECT * FROM invoices WHERE id = ?", (invoice_id,))
    if not rows:
        raise AppError("invoice_not_found", f"no invoice {invoice_id}", status=404)
    return _row_to_dict(rows[0])


@handler
def create_invoice(request: dict) -> dict:
    """POST /invoices"""
    def run() -> dict:
        body = request.get("body") or {}
        amount = body.get("amount_minor")
        if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
            raise AppError("invalid_amount", "amount_minor must be a positive integer")
        total = Money(amount, body.get("currency", "INR"))
        invoice_id = ids.new_id("inv")
        db.execute(
            "INSERT INTO invoices (id, customer_id, amount_minor, currency, status, due_at,"
            " created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (invoice_id, body["customer_id"], total.minor, total.currency, "open",
             body["due_at"], clock.iso()),
        )
        log.info("invoice_created", invoice_id=invoice_id, amount_minor=total.minor)
        return ok(get_invoice_record(invoice_id), status=201)
    return idempotency.once(request, run)


@handler
def get_invoice(request: dict) -> dict:
    """GET /invoices/{id}"""
    return ok(get_invoice_record(request["params"]["id"]))
