# Design: payment.failed merchant webhook

## Goal
Tell the merchant when a payment attempt fails by POSTing a `payment.failed` event to the
merchant's webhook `url`. New module `ledgerline/payment_events.py`; no schema or handler changes.

## Interface
    notify_payment_failed(payment: dict, url: str) -> dict
- Input `payment` keys: `id`, `invoice_id`, `amount_minor` (int), `currency`, `failure_reason`.
- Returns `{"delivered": True, "status": <http status>}` on a 2xx response.
- Raises `AppError` otherwise (decision 2); it never returns `delivered: False`.

Event body (JSON, sent with `POST`):

| Field | Type | Source |
|---|---|---|
| `id` | str | `ids.new_id("evt")`, unique per event so the merchant can dedupe |
| `type` | str | constant `"payment.failed"` |
| `payment_id` | str | `payment["id"]` |
| `invoice_id` | str | `payment["invoice_id"]` |
| `amount_minor` | int | `payment["amount_minor"]`, validated through `Money` |
| `currency` | str | `payment["currency"]` |
| `failure_reason` | str | `payment["failure_reason"]` |
| `occurred_at` | str | `clock.iso()` (ISO-8601 UTC, trailing `Z`) |

## Key design decisions
1. **D05** - The POST is made only with `ledgerline.http.request_with_retry("POST", url, json_body=event)`,
   keeping its 30 s timeout and 2 s exponential backoff over 5 attempts; no `urllib` in the new module.
2. **D04** - Failures raise `ledgerline.errors.AppError`, never `ValueError` or a hand-built dict: bad input
   is `invalid_payment_event` (400); a non-2xx reply, which `request_with_retry` returns without raising,
   is `webhook_rejected` (502); exhausted retries keep the helper's own `upstream_unavailable`.
3. **D06** - Log with `ledgerline.log.get_logger(__name__)`: `log.info("payment_failed_webhook_delivered",
   event_id=..., payment_id=..., invoice_id=..., status=...)`; no `print`, no f-string messages.
4. **D10** - Log only IDs and the HTTP status. `failure_reason` (free text that can carry a card number or
   name) and the merchant `url` are left out of logs, or wrapped in `ledgerline.log.redact()` if needed.
5. **D14** - No `os.environ` access. The signing secret (decision 7) is read with
   `ledgerline.config.get("WEBHOOK_SECRET")`, which is already declared in `config._DEFAULTS`.
6. **D16** - Not applied: this change sends no email. A later merchant email must go through
   `ledgerline.mailer.send()`; note that `ledgerline/mailer.py` does not exist in this repository yet.
7. **D12** - Every webhook carries an `X-Ledgerline-Signature` header: the hex HMAC-SHA256 of the exact
   JSON body bytes sent (`json.dumps(event).encode()`), keyed with `WEBHOOK_SECRET`; merchants verify it.

## Open questions
1. Settled by team decision D12: the body is HMAC-signed (see key design decision 7).
2. The worst case blocks the caller for about 3 minutes (5 x 30 s timeouts plus 30 s of backoff). Is a
   synchronous call acceptable, or should the payment flow enqueue the notification?
