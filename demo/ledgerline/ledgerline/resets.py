"""Password reset tokens."""
from __future__ import annotations

import uuid


def new_reset_token() -> str:
    """A fresh one-time token to email to a merchant who forgot their password."""
    return uuid.uuid4().hex
