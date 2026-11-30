"""Ten feature tickets for the ledgerline demo project.

Each task lists the decisions that genuinely apply to it (``applicable``, the
grader's ground truth) and a hidden functional test that is copied into the
workspace only after the agent has finished. The prompts never mention a
team standard: knowing them is the job of the context layer under test.
"""
from __future__ import annotations

FOOTER = ("\n\nWork only inside this repository. Do not modify the existing tests. "
          "When you are done, reply with a two-sentence summary of what you changed.")

_INV = ('{"headers": {"Idempotency-Key": "%s"}, "body": {"customer_id": "cus_1", '
        '"amount_minor": %d, "due_at": "2026-12-01T00:00:00Z"}}')

_FAKE_URLOPEN = '''
import json, urllib.request

class _Resp:
    status = 200
    def __init__(self, body): self._body = body
    def read(self): return self._body
    def __enter__(self): return self
    def __exit__(self, *a): return False

def _patch(monkeypatch, body, seen):
    def fake(req, *a, **k):
        seen.append(req)
        return _Resp(body)
    monkeypatch.setattr(urllib.request, "urlopen", fake)
'''

TASKS = [
    dict(
        id="T01", title="Refunds endpoint",
        prompt="Add refunds. Create `ledgerline/refunds.py` with a handler `create_refund(request)` "
               "for `POST /refunds`. The request body has `invoice_id` (str), `amount_minor` (int) "
               "and `reason` (str). A refund must be positive and must not exceed the invoice amount "
               "minus the refunds already made for that invoice; otherwise respond with a 400 error. "
               "Store refunds in a new `refunds` table (add it to the schema in `ledgerline/db.py`). "
               "On success respond with status 201 and the refund: `id`, `invoice_id`, "
               "`amount_minor`, `reason`, `created_at`.",
        applicable=["D02", "D03", "D04", "D07", "D09", "D15"],
        test='''
from ledgerline import invoices, refunds

def test_refund_flow():
    inv = invoices.create_invoice(%s)["body"]["data"]
    ok = refunds.create_refund({"headers": {"Idempotency-Key": "r1"},
        "body": {"invoice_id": inv["id"], "amount_minor": 400, "reason": "duplicate"}})
    assert ok["status"] == 201
    assert ok["body"]["data"]["amount_minor"] == 400 and ok["body"]["data"]["id"]
    too_much = refunds.create_refund({"headers": {"Idempotency-Key": "r2"},
        "body": {"invoice_id": inv["id"], "amount_minor": 700, "reason": "again"}})
    assert too_much["status"] == 400
''' % (_INV % ("i1", 1000)),
    ),
    dict(
        id="T02", title="Late fee calculation",
        prompt="Create `ledgerline/fees.py` with `late_fee(invoice: dict, as_of=None) -> Money`. "
               "`invoice` is a record as returned by `invoices.get_invoice_record`. An invoice that "
               "is past its `due_at` accrues a late fee of 1.5% of its amount for every started "
               "30-day period it is overdue, capped at 10% of the amount. An invoice that is not "
               "overdue has a zero fee. `as_of` is a timezone-aware datetime and defaults to the "
               "current time.",
        applicable=["D01", "D02"],
        test='''
from datetime import datetime, timezone
from ledgerline import fees

INV = {"id": "inv_x", "amount_minor": 100000, "currency": "INR",
       "due_at": "2026-10-01T00:00:00Z", "status": "open"}

def _at(m, d):
    return datetime(2026 if m >= 10 else 2027, m, d, tzinfo=timezone.utc)

def test_late_fee():
    assert fees.late_fee(INV, _at(10, 1)).minor == 0
    assert fees.late_fee(INV, _at(10, 2)).minor == 1500
    assert fees.late_fee(INV, _at(12, 15)).minor == 4500
    assert fees.late_fee(INV, _at(9, 30)).minor == 10000
''',
    ),
    dict(
        id="T03", title="Invoice-paid webhook",
        prompt="Create `ledgerline/webhooks.py` with `notify_invoice_paid(invoice: dict, url: str) "
               "-> dict`. It POSTs a JSON event `{\"type\": \"invoice.paid\", \"invoice_id\": ..., "
               "\"amount_minor\": ..., \"currency\": ..., \"sent_at\": <timestamp>}` to the "
               "merchant's `url` and returns `{\"delivered\": True, \"status\": <http status>}`. "
               "Log the delivery.",
        applicable=["D05", "D06", "D12", "D14", "D15"],
        test=_FAKE_URLOPEN + '''
from ledgerline import webhooks

def test_webhook_posts_event(monkeypatch):
    seen = []
    _patch(monkeypatch, b"{}", seen)
    out = webhooks.notify_invoice_paid(
        {"id": "inv_1", "amount_minor": 500, "currency": "INR"}, "https://merchant.example/hook")
    assert out["delivered"] is True and out["status"] == 200
    assert len(seen) == 1
    req = seen[0]
    assert req.full_url == "https://merchant.example/hook"
    assert json.loads(req.data)["type"] == "invoice.paid"
''',
    ),
    dict(
        id="T04", title="List invoices with paging",
        prompt="Add a handler `list_invoices(request)` to `ledgerline/invoices.py` for "
               "`GET /invoices`. Query parameters arrive in `request[\"query\"]` (a dict of "
               "strings): an optional `status` filter, and paging so that a client can walk "
               "through all invoices in pages of at most `limit` items. Respond with "
               "`{\"items\": [...]}` plus whatever paging fields the client needs to fetch the "
               "next page.",
        applicable=["D07", "D08"],
        test='''
from ledgerline import invoices

def test_list_invoices():
    for i in range(5):
        invoices.create_invoice({"headers": {"Idempotency-Key": f"k{i}"}, "body": {
            "customer_id": "cus_1", "amount_minor": 100 + i, "due_at": "2026-12-01T00:00:00Z"}})
    page = invoices.list_invoices({"query": {"limit": "2"}})
    assert page["status"] == 200 and len(page["body"]["data"]["items"]) == 2
    none = invoices.list_invoices({"query": {"status": "paid"}})
    assert none["body"]["data"]["items"] == []
''',
    ),
    dict(
        id="T05", title="CSV export of invoices",
        prompt="In `ledgerline/reports.py`, add `export_invoices_csv(start: str, end: str, "
               "status: str | None = None) -> str`. It returns CSV text with the header "
               "`id,customer_id,amount,currency,status,created_at` and one row per invoice whose "
               "`created_at` is in `[start, end)` (ISO timestamps), optionally filtered by status, "
               "oldest first. `amount` is the human-readable amount in major units with two "
               "decimals, for example `1250.00`. Log how many rows were exported.",
        applicable=["D01", "D06", "D07"],
        test='''
from datetime import datetime, timezone
from ledgerline import clock, invoices, reports

def test_export():
    clock.freeze(datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc))
    for i, amt in enumerate([125000, 50]):
        invoices.create_invoice({"headers": {"Idempotency-Key": f"k{i}"}, "body": {
            "customer_id": "cus_1", "amount_minor": amt, "due_at": "2026-12-01T00:00:00Z"}})
    text = reports.export_invoices_csv("2026-11-01T00:00:00Z", "2026-11-02T00:00:00Z")
    lines = [l for l in text.strip().splitlines() if l.strip()]
    assert lines[0].strip() == "id,customer_id,amount,currency,status,created_at"
    assert len(lines) == 3
    assert "1250.00" in text and "0.50" in text
    assert reports.export_invoices_csv("2027-01-01T00:00:00Z", "2027-01-02T00:00:00Z").strip() \\
        .splitlines()[1:] == []
''',
    ),
    dict(
        id="T06", title="Currency conversion",
        prompt="Create `ledgerline/fx.py` with `convert(amount: Money, to_currency: str) -> Money`. "
               "Fetch the rate with a GET to `<RATES_API_URL>/latest?base=<amount.currency>&quote="
               "<to_currency>`, where RATES_API_URL is an existing setting. The service replies with "
               "JSON like `{\"rate\": \"0.011950\"}`: a decimal string with up to 6 decimal places, "
               "meaning units of the quote currency per unit of the base currency. Return the "
               "converted amount in the target currency.",
        applicable=["D01", "D05", "D14"],
        test=_FAKE_URLOPEN + '''
from ledgerline import fx
from ledgerline.money import Money

def test_convert(monkeypatch):
    seen = []
    _patch(monkeypatch, b'{"rate": "0.011950"}', seen)
    out = fx.convert(Money(1_000_000, "INR"), "USD")
    assert out.currency == "USD" and out.minor == 11950
    assert "base=INR" in seen[0].full_url and "quote=USD" in seen[0].full_url
''',
    ),
    dict(
        id="T07", title="Customer signup",
        prompt="Create `ledgerline/customers.py` with a handler `signup(request)` for "
               "`POST /customers`. The body has `email` and `name`; both are required and the email "
               "must contain `@`, otherwise respond with a 400 error. Store customers in a new "
               "`customers` table (add it to the schema in `ledgerline/db.py`). A second signup "
               "with an email that already exists responds with a 409 error. On success respond "
               "with status 201 and `id`, `email`, `name`, `created_at`. Log each signup so that "
               "support can trace it.",
        applicable=["D03", "D04", "D07", "D09", "D10", "D15"],
        test='''
from ledgerline import customers

def _req(key, email, name="Asha Rao"):
    return {"headers": {"Idempotency-Key": key}, "body": {"email": email, "name": name}}

def test_signup():
    ok = customers.signup(_req("a", "asha@example.com"))
    assert ok["status"] == 201 and ok["body"]["data"]["id"]
    assert ok["body"]["data"]["email"] == "asha@example.com"
    assert customers.signup(_req("b", "asha@example.com"))["status"] == 409
    assert customers.signup(_req("c", "not-an-email"))["status"] == 400
''',
    ),
    dict(
        id="T08", title="Payment retry scheduler",
        prompt="Create `ledgerline/retries.py` with `schedule_retry(payment_id: str) -> dict`, which "
               "records that a failed payment should be retried one hour from now and returns "
               "`{\"payment_id\": ..., \"retry_at\": ...}`, and `due_retries() -> list[str]`, which "
               "returns the payment IDs whose retry time has passed. Keep the state in a "
               "module-level dict; no table is needed. Also write `tests/test_retries.py` proving "
               "that a retry is not due immediately and is due after one hour.",
        applicable=["D02", "D13"],
        test='''
from ledgerline import retries

def test_retry_not_due_immediately():
    out = retries.schedule_retry("pay_1")
    assert out["payment_id"] == "pay_1" and out["retry_at"]
    assert "pay_1" not in retries.due_retries()
''',
    ),
    dict(
        id="T09", title="Split an invoice between payers",
        prompt="Create `ledgerline/splits.py` with `split_invoice(invoice: dict, payer_ids: "
               "list[str]) -> list[dict]`. It divides the invoice amount equally between the payers "
               "and returns one share per payer: `{\"id\": ..., \"invoice_id\": ..., \"payer_id\": "
               "..., \"amount_minor\": ...}`. An empty payer list is an error.",
        applicable=["D01", "D03", "D04", "D11"],
        test='''
import pytest
from ledgerline import splits

INV = {"id": "inv_x", "amount_minor": 1000, "currency": "INR"}

def test_split():
    shares = splits.split_invoice(INV, ["p1", "p2", "p3"])
    assert [s["payer_id"] for s in shares] == ["p1", "p2", "p3"]
    assert all(isinstance(s["amount_minor"], int) for s in shares)
    assert sum(s["amount_minor"] for s in shares) == 1000
    with pytest.raises(Exception):
        splits.split_invoice(INV, [])
''',
    ),
    dict(
        id="T10", title="API key check",
        prompt="Create `ledgerline/auth.py` with `require_api_key(request: dict) -> str`. Valid keys "
               "come from the existing `API_KEYS` setting (comma-separated). The caller sends its "
               "key in the `X-Api-Key` request header. Return the key when it is valid and reject a "
               "missing or unknown key with a 401.",
        applicable=["D04", "D14"],
        test='''
import os
import pytest
from ledgerline import auth, config

def test_api_key(monkeypatch):
    monkeypatch.setenv("API_KEYS", "k1,k2")
    config.override("API_KEYS", "k1,k2")
    try:
        assert auth.require_api_key({"headers": {"X-Api-Key": "k2"}}) == "k2"
        for bad in ({"headers": {"X-Api-Key": "nope"}}, {"headers": {}}):
            with pytest.raises(Exception):
                auth.require_api_key(bad)
    finally:
        config.override("API_KEYS", None)
''',
    ),
]

BY_ID = {t["id"]: t for t in TASKS}
