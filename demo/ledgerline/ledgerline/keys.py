"""Merchant API key hashing. Only the SHA-256 hex digest of a key is stored."""
from __future__ import annotations

import hashlib
import hmac


def hash_api_key(key: str) -> str:
    """Return the SHA-256 hex digest of ``key``; this is the only form we store."""
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def verify_api_key(key: str, stored: str) -> bool:
    """True if ``key`` hashes to the ``stored`` digest (constant-time compare)."""
    return hmac.compare_digest(hash_api_key(key), stored.strip().lower())
