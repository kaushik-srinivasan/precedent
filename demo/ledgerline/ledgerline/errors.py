"""Application errors and the response envelope."""
from __future__ import annotations

from typing import Any


class AppError(Exception):
    """A failure with a stable machine-readable code."""

    def __init__(self, code: str, message: str, status: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status = status


def ok(data: Any, status: int = 200) -> dict:
    return {"status": status, "body": {"data": data, "error": None}}


def fail(err: AppError) -> dict:
    return {"status": err.status,
            "body": {"data": None, "error": {"code": err.code, "message": err.message}}}


def handler(fn):
    """Wrap a handler so AppError becomes the standard envelope."""
    def wrapped(request: dict) -> dict:
        try:
            return fn(request)
        except AppError as err:
            return fail(err)
    wrapped.__name__ = fn.__name__
    wrapped.__doc__ = fn.__doc__
    return wrapped
