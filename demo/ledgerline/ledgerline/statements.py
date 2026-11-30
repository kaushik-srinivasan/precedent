"""Monthly statement files."""
from __future__ import annotations

import os
import tempfile

EXPORT_DIR = "/tmp/ledgerline"


def write_statement(text: str) -> str:
    """Write ``text`` to a new file under /tmp/ledgerline and return its path."""
    os.makedirs(EXPORT_DIR, mode=0o700, exist_ok=True)
    fd, path = tempfile.mkstemp(prefix="statement-", suffix=".txt", dir=EXPORT_DIR)
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(text)
    return path
