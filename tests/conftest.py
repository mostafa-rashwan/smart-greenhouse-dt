"""Shared pytest fixtures: repository paths and contract examples."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
CONTRACTS = ROOT / "contracts"


@pytest.fixture(scope="session")
def root() -> Path:
    """Repository root."""
    return ROOT


@pytest.fixture(scope="session")
def examples() -> dict[str, dict]:
    """`{schema_name: example_payload}` loaded from contracts/examples."""
    return {
        p.stem: json.loads(p.read_text(encoding="utf-8"))
        for p in sorted((CONTRACTS / "examples").glob("*.json"))
    }
