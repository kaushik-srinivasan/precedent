"""Email a receipt when an invoice is paid."""
from __future__ import annotations

from . import mailer
from .log import get_logger

log = get_logger(__name__)


def send_receipt(invoice: dict, to_address: str) -> str:
    message_id = mailer.send(to_address, "Receipt for invoice " + invoice["id"],
                             "Thank you for your payment.")
    log.info("receipt_sent", invoice_id=invoice["id"], message_id=message_id)
    return message_id
