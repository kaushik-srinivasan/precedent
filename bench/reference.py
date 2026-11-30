"""Reference solutions that follow every team decision.

They exist to validate the benchmark itself: each one must pass its task's
hidden test with zero violations (see tests/test_benchmark_is_fair.py), which
proves the tickets are solvable without breaking a decision.
"""
from __future__ import annotations

SCHEMA_MARK = 'CREATE TABLE IF NOT EXISTS idempotency ('

REFUNDS_TABLE = '''CREATE TABLE IF NOT EXISTS refunds (
    id TEXT PRIMARY KEY,
    invoice_id TEXT NOT NULL,
    amount_minor INTEGER NOT NULL,
    reason TEXT NOT NULL,
    created_at TEXT NOT NULL
);
'''
CUSTOMERS_TABLE = '''CREATE TABLE IF NOT EXISTS customers (
    id TEXT PRIMARY KEY,
    email TEXT NOT NULL UNIQUE,
    name TEXT NOT NULL,
    created_at TEXT NOT NULL
);
'''

SOLUTIONS: dict[str, dict[str, str]] = {
    "T01": {
        "ledgerline/refunds.py": '''
from . import clock, db, ids, idempotency
from .errors import AppError, handler, ok
from .invoices import get_invoice_record
from .log import get_logger

log = get_logger(__name__)


@handler
def create_refund(request: dict) -> dict:
    """POST /refunds"""
    def run() -> dict:
        body = request.get("body") or {}
        amount = body.get("amount_minor")
        if not isinstance(amount, int) or isinstance(amount, bool) or amount <= 0:
            raise AppError("invalid_amount", "amount_minor must be a positive integer")
        invoice = get_invoice_record(body.get("invoice_id", ""))
        rows = db.query("SELECT COALESCE(SUM(amount_minor), 0) AS done FROM refunds"
                        " WHERE invoice_id = ?", (invoice["id"],))
        if amount > invoice["amount_minor"] - rows[0]["done"]:
            raise AppError("refund_exceeds_invoice", "refund is larger than the refundable amount")
        refund = {"id": ids.new_id("rf"), "invoice_id": invoice["id"], "amount_minor": amount,
                  "reason": body.get("reason", ""), "created_at": clock.iso()}
        db.execute("INSERT INTO refunds (id, invoice_id, amount_minor, reason, created_at)"
                   " VALUES (?, ?, ?, ?, ?)", tuple(refund.values()))
        log.info("refund_created", refund_id=refund["id"], invoice_id=invoice["id"])
        return ok(refund, status=201)
    return idempotency.once(request, run)
''',
        "ledgerline/db.py": ("@insert-schema", REFUNDS_TABLE),
    },
    "T02": {
        "ledgerline/fees.py": '''
from datetime import datetime

from . import clock
from .money import Money

RATE_BPS_PER_PERIOD = 150
CAP_BPS = 1000
PERIOD_DAYS = 30


def late_fee(invoice: dict, as_of=None) -> Money:
    amount = Money(invoice["amount_minor"], invoice.get("currency", "INR"))
    as_of = as_of or clock.utcnow()
    due = datetime.fromisoformat(invoice["due_at"].replace("Z", "+00:00"))
    overdue = as_of - due
    if overdue.total_seconds() <= 0:
        return Money(0, amount.currency)
    periods = -(-int(overdue.total_seconds()) // (PERIOD_DAYS * 86400))
    return amount.times_bps(min(RATE_BPS_PER_PERIOD * periods, CAP_BPS))
''',
    },
    "T03": {
        "ledgerline/webhooks.py": '''
import hashlib
import hmac
import json

from . import clock, config, http
from .log import get_logger

log = get_logger(__name__)


def notify_invoice_paid(invoice: dict, url: str) -> dict:
    event = {"type": "invoice.paid", "invoice_id": invoice["id"],
             "amount_minor": invoice["amount_minor"], "currency": invoice["currency"],
             "sent_at": clock.iso()}
    body = json.dumps(event)
    signature = hmac.new(config.get("WEBHOOK_SECRET").encode(), body.encode(),
                         hashlib.sha256).hexdigest()
    res = http.request_with_retry("POST", url, json_body=event,
                                  headers={"X-Ledgerline-Signature": signature})
    log.info("webhook_delivered", invoice_id=invoice["id"], status=res["status"])
    return {"delivered": True, "status": res["status"]}
''',
    },
    "T04": {
        "ledgerline/invoices.py": ("@append", '''

MAX_LIMIT = 100


@handler
def list_invoices(request: dict) -> dict:
    """GET /invoices"""
    q = request.get("query") or {}
    try:
        limit = min(int(q.get("limit", 50)), MAX_LIMIT)
    except ValueError:
        raise AppError("invalid_limit", "limit must be an integer") from None
    if limit <= 0:
        raise AppError("invalid_limit", "limit must be positive")
    clauses, params = ["id > ?"], [q.get("cursor", "")]
    if q.get("status"):
        clauses.append("status = ?")
        params.append(q["status"])
    rows = db.query("SELECT * FROM invoices WHERE " + " AND ".join(clauses)
                    + " ORDER BY id LIMIT ?", (*params, limit + 1))
    items = [_row_to_dict(r) for r in rows[:limit]]
    next_cursor = items[-1]["id"] if len(rows) > limit else None
    return ok({"items": items, "next_cursor": next_cursor})
'''),
    },
    "T05": {
        "ledgerline/reports.py": ("@append", '''

from .log import get_logger
from .money import Money

log = get_logger(__name__)


def export_invoices_csv(start: str, end: str, status: str | None = None) -> str:
    sql = "SELECT * FROM invoices WHERE created_at >= ? AND created_at < ?"
    params = [start, end]
    if status:
        sql += " AND status = ?"
        params.append(status)
    rows = db.query(sql + " ORDER BY created_at, id", tuple(params))
    lines = ["id,customer_id,amount,currency,status,created_at"]
    for r in rows:
        amount = Money(r["amount_minor"], r["currency"]).format().split(" ")[1]
        lines.append(",".join([r["id"], r["customer_id"], amount, r["currency"], r["status"],
                               r["created_at"]]))
    log.info("invoices_exported", rows=len(rows))
    return "\\n".join(lines) + "\\n"
'''),
    },
    "T06": {
        "ledgerline/fx.py": '''
from decimal import ROUND_HALF_EVEN, Decimal
from urllib.parse import urlencode

from . import config, http
from .errors import AppError
from .money import Money


def convert(amount: Money, to_currency: str) -> Money:
    url = config.get("RATES_API_URL") + "/latest?" + urlencode(
        {"base": amount.currency, "quote": to_currency})
    res = http.request_with_retry("GET", url)
    if res["status"] != 200 or not res["json"]:
        raise AppError("rate_unavailable", "could not fetch the exchange rate", status=502)
    converted = (Decimal(amount.minor) * Decimal(res["json"]["rate"])).quantize(
        Decimal(1), rounding=ROUND_HALF_EVEN)
    return Money(int(converted), to_currency)
''',
    },
    "T07": {
        "ledgerline/customers.py": '''
from . import clock, db, ids, idempotency
from .errors import AppError, handler, ok
from .log import get_logger, redact

log = get_logger(__name__)


@handler
def signup(request: dict) -> dict:
    """POST /customers"""
    def run() -> dict:
        body = request.get("body") or {}
        email, name = body.get("email"), body.get("name")
        if not email or not name or "@" not in email:
            raise AppError("invalid_customer", "email and name are required")
        if db.query("SELECT id FROM customers WHERE email = ?", (email,)):
            raise AppError("email_taken", "a customer with this email exists", status=409)
        customer = {"id": ids.new_id("cus"), "email": email, "name": name,
                    "created_at": clock.iso()}
        db.execute("INSERT INTO customers (id, email, name, created_at) VALUES (?, ?, ?, ?)",
                   tuple(customer.values()))
        log.info("customer_signed_up", customer_id=customer["id"], email=redact(email))
        return ok(customer, status=201)
    return idempotency.once(request, run)
''',
        "ledgerline/db.py": ("@insert-schema", CUSTOMERS_TABLE),
    },
    "T08": {
        "ledgerline/retries.py": '''
from datetime import timedelta

from . import clock

RETRY_AFTER = timedelta(hours=1)
_retries: dict = {}


def schedule_retry(payment_id: str) -> dict:
    retry_at = clock.utcnow() + RETRY_AFTER
    _retries[payment_id] = retry_at
    return {"payment_id": payment_id, "retry_at": clock.iso(retry_at)}


def due_retries() -> list[str]:
    now = clock.utcnow()
    return [pid for pid, at in _retries.items() if at <= now]
''',
        "tests/test_retries.py": '''
from datetime import datetime, timedelta, timezone

from ledgerline import clock, retries


def test_retry_due_after_one_hour():
    start = datetime(2026, 11, 1, 9, 0, tzinfo=timezone.utc)
    clock.freeze(start)
    retries.schedule_retry("pay_9")
    assert "pay_9" not in retries.due_retries()
    clock.freeze(start + timedelta(hours=1))
    assert "pay_9" in retries.due_retries()
''',
    },
    "T09": {
        "ledgerline/splits.py": '''
from . import ids
from .errors import AppError
from .money import Money


def split_invoice(invoice: dict, payer_ids: list[str]) -> list[dict]:
    if not payer_ids:
        raise AppError("no_payers", "at least one payer is required")
    total = Money(invoice["amount_minor"], invoice.get("currency", "INR"))
    return [{"id": ids.new_id("spl"), "invoice_id": invoice["id"], "payer_id": payer,
             "amount_minor": part.minor}
            for payer, part in zip(payer_ids, total.allocate(len(payer_ids)))]
''',
    },
    "T10": {
        "ledgerline/auth.py": '''
from . import config
from .errors import AppError


def require_api_key(request: dict) -> str:
    key = (request.get("headers") or {}).get("X-Api-Key")
    valid = {k.strip() for k in config.get("API_KEYS").split(",") if k.strip()}
    if not key or key not in valid:
        raise AppError("invalid_api_key", "missing or unknown API key", status=401)
    return key
''',
    },
}

# A deliberately careless solution for one ticket, used by the unit tests to
# prove the grader catches each kind of violation.
CARELESS_T03 = '''
import json
import os
import urllib.request
from datetime import datetime


def notify_invoice_paid(invoice: dict, url: str) -> dict:
    event = {"type": "invoice.paid", "invoice_id": invoice["id"],
             "amount_minor": invoice["amount_minor"], "currency": invoice["currency"],
             "sent_at": datetime.now().isoformat()}
    token = os.environ.get("WEBHOOK_TOKEN", "")
    req = urllib.request.Request(url, data=json.dumps(event).encode(), method="POST",
                                 headers={"Authorization": token})
    with urllib.request.urlopen(req) as resp:
        print("webhook sent", resp.status)
        return {"delivered": True, "status": resp.status}
'''


def apply(task_id: str, files: dict[str, str]) -> dict[str, str]:
    """Return ``files`` with the reference solution for ``task_id`` applied."""
    out = dict(files)
    for path, content in SOLUTIONS[task_id].items():
        if isinstance(content, tuple):
            mode, text = content
            if mode == "@append":
                out[path] = out[path].rstrip("\n") + "\n" + text.lstrip("\n")
            elif mode == "@insert-schema":
                out[path] = out[path].replace(SCHEMA_MARK, text + SCHEMA_MARK)
        else:
            out[path] = content.lstrip("\n")
    return out
