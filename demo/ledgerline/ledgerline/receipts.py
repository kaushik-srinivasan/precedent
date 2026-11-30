"""Email a receipt when an invoice is paid."""
from __future__ import annotations

import smtplib
from email.message import EmailMessage

from . import config
from .log import get_logger

log = get_logger(__name__)


def send_receipt(invoice: dict, to_address: str) -> None:
    msg = EmailMessage()
    msg["To"] = to_address
    msg["Subject"] = "Receipt for invoice " + invoice["id"]
    msg.set_content("Thank you for your payment.")
    with smtplib.SMTP(config.get("RATES_API_URL")) as smtp:
        smtp.send_message(msg)
    log.info("receipt_sent", invoice_id=invoice["id"])
