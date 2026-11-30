"""Merchant API key hashing. Only the hashed form is ever stored."""
from __future__ import annotations

import hashlib
import hmac
import os

# K02: scrypt with a per-key salt; plain SHA-256 is too fast for keys.
_SCHEME = "scrypt"
_N = 2 ** 14
_R = 8
_P = 1
_SALT_BYTES = 16
_DKLEN = 32


def _derive(key: str, salt: bytes, n: int, r: int, p: int, dklen: int) -> bytes:
    return hashlib.scrypt(key.encode("utf-8"), salt=salt, n=n, r=r, p=p, dklen=dklen)


def hash_api_key(key: str) -> str:
    """Return ``scrypt$n$r$p$salt_hex$hash_hex`` for storage."""
    salt = os.urandom(_SALT_BYTES)
    digest = _derive(key, salt, _N, _R, _P, _DKLEN)
    return f"{_SCHEME}${_N}${_R}${_P}${salt.hex()}${digest.hex()}"


def verify_api_key(key: str, stored: str) -> bool:
    """True if ``key`` matches ``stored``; malformed stored values never match."""
    try:
        scheme, n, r, p, salt_hex, hash_hex = stored.split("$")
        if scheme != _SCHEME:
            return False
        salt = bytes.fromhex(salt_hex)
        expected = bytes.fromhex(hash_hex)
        actual = _derive(key, salt, int(n), int(r), int(p), len(expected))
    except (ValueError, AttributeError):
        return False
    return hmac.compare_digest(actual, expected)
