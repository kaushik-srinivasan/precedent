"""Typed access to configuration. The only module that reads os.environ."""
from __future__ import annotations

import os

_DEFAULTS = {
    "LEDGERLINE_DB": ":memory:",
    "RATES_API_URL": "https://rates.internal.example/v1",
    "WEBHOOK_SECRET": "",
    "API_KEYS": "",
}
_overrides: dict[str, str] = {}


def get(name: str) -> str:
    """Return a known setting; unknown names are a programming error."""
    if name not in _DEFAULTS:
        raise KeyError(f"unknown setting {name!r}; declare it in config._DEFAULTS")
    if name in _overrides:
        return _overrides[name]
    return os.environ.get(name, _DEFAULTS[name])


def override(name: str, value: str | None) -> None:
    """Set (or clear with None) a setting. Tests only."""
    if value is None:
        _overrides.pop(name, None)
    else:
        _overrides[name] = value
