"""Token counting for context-size metrics.

Uses ``tiktoken`` (cl100k_base) when it is installed and falls back to the
usual four-characters-per-token estimate. Reports say which one was used.
Model-billed totals in the benchmark never come from here: they are the
numbers each coding agent reports for its own run.
"""
from __future__ import annotations

import math

try:  # optional dependency
    import tiktoken

    _ENC = tiktoken.get_encoding("cl100k_base")
except Exception:  # pragma: no cover - exercised when tiktoken is absent
    _ENC = None

METHOD = "tiktoken cl100k_base" if _ENC else "chars/4 estimate"


def count_tokens(text: str) -> int:
    if not text:
        return 0
    if _ENC is not None:
        return len(_ENC.encode(text, disallowed_special=()))
    return math.ceil(len(text) / 4)
