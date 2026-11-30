"""Payment events webhook notification."""
from __future__ import annotations

import hashlib
import hmac
import json

from . import clock, config, http, ids
from .errors import AppError
from .log import get_logger
from .money import Money

log = get_logger(__name__)


def notify_payment_failed(payment: dict, url: str) -> dict:
    """Send a payment.failed webhook event to the merchant URL."""
    if not isinstance(payment, dict):
        raise AppError("invalid_payment_event", "payment must be a dictionary", status=400)

    required_keys = ["id", "invoice_id", "amount_minor", "currency", "failure_reason"]
    for key in required_keys:
        if key not in payment:
            raise AppError("invalid_payment_event", f"missing required key: {key}", status=400)

    if not isinstance(payment["id"], str) or not payment["id"].strip():
        raise AppError("invalid_payment_event", "payment id must be a non-empty string", status=400)
    if not isinstance(payment["invoice_id"], str) or not payment["invoice_id"].strip():
        raise AppError("invalid_payment_event", "invoice_id must be a non-empty string", status=400)
    if not isinstance(payment["currency"], str) or not payment["currency"].strip():
        raise AppError("invalid_payment_event", "currency must be a non-empty string", status=400)
    if not isinstance(payment["failure_reason"], str):
        raise AppError("invalid_payment_event", "failure_reason must be a string", status=400)

    try:
        Money(payment["amount_minor"], payment["currency"])
    except (TypeError, ValueError) as e:
        raise AppError("invalid_payment_event", f"invalid amount or currency: {e}", status=400)

    if not isinstance(payment["amount_minor"], int) or isinstance(payment["amount_minor"], bool) or payment["amount_minor"] < 0:
        raise AppError("invalid_payment_event", "amount_minor must be a non-negative integer", status=400)

    if not isinstance(url, str) or not url.strip():
        raise AppError("invalid_payment_event", "url must be a non-empty string", status=400)

    event_id = ids.new_id("evt")
    event = {
        "id": event_id,
        "type": "payment.failed",
        "payment_id": payment["id"],
        "invoice_id": payment["invoice_id"],
        "amount_minor": payment["amount_minor"],
        "currency": payment["currency"],
        "failure_reason": payment["failure_reason"],
        "occurred_at": clock.iso(),
    }

    # D12: sign the exact bytes request_with_retry sends (json.dumps(json_body).encode()).
    body = json.dumps(event).encode()
    signature = hmac.new(config.get("WEBHOOK_SECRET").encode(), body, hashlib.sha256).hexdigest()
    res = http.request_with_retry(
        "POST", url, json_body=event, headers={"X-Ledgerline-Signature": signature}
    )
    status = res["status"]

    if not (200 <= status <= 299):
        raise AppError("webhook_rejected", f"webhook rejected with status {status}", status=502)

    log.info(
        "payment_failed_webhook_delivered",
        event_id=event_id,
        payment_id=payment["id"],
        invoice_id=payment["invoice_id"],
        status=status,
    )

    return {"delivered": True, "status": status}
