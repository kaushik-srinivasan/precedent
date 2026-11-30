"""Outgoing email. Every message is queued here; nothing else talks to a mail server."""
from __future__ import annotations

from . import clock, ids
from .log import get_logger

log = get_logger(__name__)
_outbox: list[dict] = []


def send(to_address: str, subject: str, body: str) -> str:
    """Queue one message and return its id."""
    message_id = ids.new_id("msg")
    _outbox.append({"id": message_id, "to": to_address, "subject": subject, "body": body,
                    "queued_at": clock.iso()})
    log.info("email_queued", message_id=message_id)
    return message_id


def outbox() -> list[dict]:
    return list(_outbox)
