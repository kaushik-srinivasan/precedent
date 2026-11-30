"""Replay protection for mutating handlers."""
from __future__ import annotations

import json
from typing import Callable

from . import db
from .errors import AppError


def once(request: dict, fn: Callable[[], dict]) -> dict:
    """Run ``fn`` at most once per Idempotency-Key and replay its response."""
    key = (request.get("headers") or {}).get("Idempotency-Key")
    if not key:
        raise AppError("idempotency_key_required",
                       "mutating requests need an Idempotency-Key header", status=400)
    rows = db.query("SELECT response FROM idempotency WHERE key = ?", (key,))
    if rows:
        return json.loads(rows[0]["response"])
    response = fn()
    db.execute("INSERT INTO idempotency (key, response) VALUES (?, ?)",
               (key, json.dumps(response)))
    return response
