"""Prefixed, time-sortable identifiers."""
from __future__ import annotations

import secrets

from . import clock

_ALPHABET = "0123456789abcdefghjkmnpqrstvwxyz"


def new_id(prefix: str) -> str:
    """Return ``<prefix>_<26 chars>``: 48-bit millisecond time + 80 random bits."""
    ms = int(clock.utcnow().timestamp() * 1000)
    n = (ms << 80) | secrets.randbits(80)
    chars = []
    for _ in range(26):
        n, rem = divmod(n, 32)
        chars.append(_ALPHABET[rem])
    return f"{prefix}_{''.join(reversed(chars))}"
