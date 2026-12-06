"""Validate MQTT payloads against the JSON Schemas in `contracts/schemas/`.

Why: the schemas are the single written contract between Python, firmware and Node-RED.
Validating every outgoing payload catches contract drift the moment it happens.
"""

from __future__ import annotations

import json
from functools import cache
from pathlib import Path

from jsonschema import Draft202012Validator

SCHEMA_DIR = Path(__file__).resolve().parents[3] / "contracts" / "schemas"
NAMES = (
    "telemetry", "cmd", "state", "status", "alarm", "predict",
    "whatif_req", "whatif_res", "sim_env", "sim_truth",
)


@cache
def _validator(name: str) -> Draft202012Validator:
    path = SCHEMA_DIR / f"{name}.schema.json"
    if not path.is_file():
        raise ValueError(f"unknown schema '{name}' (looked for {path})")
    return Draft202012Validator(json.loads(path.read_text(encoding="utf-8")))


def validate(name: str, payload: dict) -> None:
    """Raise `ValueError("<name>: <json path>: <message>")` if `payload` breaks schema `name`."""
    errors = sorted(_validator(name).iter_errors(payload), key=lambda e: list(e.path))
    if errors:
        err = errors[0]
        path = "/".join(str(p) for p in err.path) or "<root>"
        raise ValueError(f"{name}: {path}: {err.message}")
