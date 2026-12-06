"""Short unique ids for commands and what-if requests (e.g. `dash-8f3a2c`)."""

from __future__ import annotations

import secrets


def new_id(prefix: str) -> str:
    """Return `prefix-` followed by 6 random hex characters (fits the 32-char cmd id limit)."""
    return f"{prefix}-{secrets.token_hex(3)}"
