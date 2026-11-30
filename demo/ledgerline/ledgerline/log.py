"""Structured logging: one JSON object per event."""
from __future__ import annotations

import json
import sys

from . import clock

PII_KEYS = {"email", "phone", "pan", "card_number", "name", "address"}


def redact(value: str) -> str:
    """Mask a personal value, keeping two characters for debugging."""
    value = str(value)
    return value[:2] + "***" if len(value) > 2 else "***"


class Logger:
    def __init__(self, name: str):
        self.name = name

    def _emit(self, level: str, event: str, fields: dict) -> None:
        rec = {"ts": clock.iso(), "level": level, "logger": self.name, "event": event}
        rec.update(fields)
        sys.stderr.write(json.dumps(rec, default=str) + "\n")

    def info(self, event: str, **fields) -> None:
        self._emit("info", event, fields)

    def warning(self, event: str, **fields) -> None:
        self._emit("warning", event, fields)

    def error(self, event: str, **fields) -> None:
        self._emit("error", event, fields)


def get_logger(name: str) -> Logger:
    return Logger(name)
