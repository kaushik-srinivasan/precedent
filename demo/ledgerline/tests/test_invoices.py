from datetime import datetime, timezone

from ledgerline import clock, invoices
from ledgerline.money import Money


def _req(body, key="k1"):
    return {"headers": {"Idempotency-Key": key}, "body": body}


def test_create_and_get():
    clock.freeze(datetime(2026, 11, 1, 12, 0, tzinfo=timezone.utc))
    res = invoices.create_invoice(_req(
        {"customer_id": "cus_1", "amount_minor": 125000, "due_at": "2026-12-01T00:00:00Z"}))
    assert res["status"] == 201
    inv = res["body"]["data"]
    assert inv["id"].startswith("inv_") and inv["created_at"] == "2026-11-01T12:00:00Z"
    got = invoices.get_invoice({"params": {"id": inv["id"]}})
    assert got["body"]["data"]["amount_minor"] == 125000


def test_idempotent_replay():
    body = {"customer_id": "cus_1", "amount_minor": 500, "due_at": "2026-12-01T00:00:00Z"}
    first = invoices.create_invoice(_req(body, "same"))
    second = invoices.create_invoice(_req(body, "same"))
    assert first == second


def test_missing_key_and_bad_amount_use_envelope():
    res = invoices.create_invoice({"headers": {}, "body": {}})
    assert res["status"] == 400 and res["body"]["error"]["code"] == "idempotency_key_required"
    res = invoices.create_invoice(_req({"customer_id": "c", "amount_minor": 1.5, "due_at": "x"}))
    assert res["body"]["error"]["code"] == "invalid_amount"


def test_not_found():
    res = invoices.get_invoice({"params": {"id": "inv_nope"}})
    assert res["status"] == 404 and res["body"]["data"] is None


def test_money_allocate_and_bps():
    shares = Money(1000).allocate(3)
    assert [s.minor for s in shares] == [334, 333, 333]
    assert Money(100000).times_bps(150).minor == 1500
