"""The only place the service reads the wall clock."""
from __future__ import annotations

from datetime import datetime, timezone

_frozen: datetime | None = None


def utcnow() -> datetime:
    """Current time as an aware UTC datetime (freezable in tests)."""
    return _frozen or datetime.now(timezone.utc)


def iso(ts: datetime | None = None) -> str:
    """ISO-8601 UTC with a trailing Z, the wire format for every timestamp."""
    ts = ts or utcnow()
    return ts.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def freeze(ts: datetime | None) -> None:
    """Freeze (or unfreeze with None) the clock. Tests only."""
    global _frozen
    _frozen = ts
