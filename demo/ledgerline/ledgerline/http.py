"""Outbound HTTP. Everything that leaves the process goes through here."""
from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from typing import Any, Callable

from .errors import AppError

DEFAULT_TIMEOUT_S = 30
MAX_ATTEMPTS = 5
BACKOFF_START_S = 2.0


def _urllib_transport(method, url, body, headers, timeout):
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode()
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode()


# Swappable in tests: (method, url, body, headers, timeout) -> (status, text)
transport: Callable = _urllib_transport
sleep: Callable[[float], None] = time.sleep


def request_with_retry(method: str, url: str, *, json_body: Any = None,
                       headers: dict | None = None,
                       timeout: float = DEFAULT_TIMEOUT_S) -> dict:
    """Call ``url`` with a timeout, retrying 5xx and network errors.

    Exponential backoff starts at 2 seconds and stops after 5 attempts.
    """
    body = json.dumps(json_body).encode() if json_body is not None else None
    hdrs = {"Content-Type": "application/json", **(headers or {})}
    delay = BACKOFF_START_S
    last = "no attempt made"
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            status, text = transport(method, url, body, hdrs, timeout)
            if status < 500:
                return {"status": status, "json": json.loads(text) if text else None}
            last = f"HTTP {status}"
        except OSError as e:
            last = str(e)
        if attempt < MAX_ATTEMPTS:
            sleep(delay)
            delay *= 2
    raise AppError("upstream_unavailable", f"{method} {url} failed: {last}", status=502)
