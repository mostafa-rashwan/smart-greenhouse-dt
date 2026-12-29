"""The MQTT wrapper of the twin must survive bad input without corrupting the engine (no broker needed)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from ghdt.common.settings import Settings
from ghdt.twin.model import PARAMS_PATH
from ghdt.twin.service import TwinService

EXAMPLES = Path(__file__).resolve().parents[2] / "contracts" / "examples"
TELEMETRY = json.loads((EXAMPLES / "telemetry.json").read_text(encoding="utf-8"))


@pytest.fixture
def svc() -> TwinService:
    s = TwinService(Settings.load(None), str(PARAMS_PATH))
    s.handle(s.topics.telemetry, json.dumps(TELEMETRY).encode())
    assert s.engine.last_ts == TELEMETRY["ts"]
    return s


@pytest.mark.parametrize(
    "bad",
    [
        {"temp": float("nan")},
        {"temp": 900.0},
        {"soil": None},
        {"ts": "now"},
        {"act": {"fan": 7, "heater": 0, "pump": 0, "grow": 0}},
    ],
    ids=["nan", "outside sensor range", "no soil value", "text timestamp", "unknown fan state"],
)
def test_invalid_telemetry_is_ignored(svc: TwinService, bad: dict) -> None:
    before = svc.engine.kf.x
    svc.handle(svc.topics.telemetry, json.dumps({**TELEMETRY, "ts": TELEMETRY["ts"] + 5000, **bad}).encode())
    assert svc.engine.kf.x == before
    assert svc.engine.last_ts == TELEMETRY["ts"]


def test_whatif_request_with_an_absurd_horizon_is_refused(svc: TwinService, monkeypatch) -> None:
    sent = []
    monkeypatch.setattr(svc, "_pub", lambda topic, payload, qos=0: sent.append(topic))
    req = {"v": 1, "id": "wi-1", "h_s": 1800, "act": {"fan": 1}}
    svc.handle(svc.topics.whatif_req, json.dumps({**req, "h_s": 10**8}).encode())
    assert sent == []
    svc.handle(svc.topics.whatif_req, json.dumps(req).encode())
    assert sent == [svc.topics.whatif_res]
