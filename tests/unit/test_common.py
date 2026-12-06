"""Unit tests for ghdt.common helpers."""

from __future__ import annotations

from pathlib import Path

from ghdt.common.clock import SimClock
from ghdt.common.ids import new_id
from ghdt.common.settings import Settings, parse_env_file
from ghdt.common.topics import Topics


def test_topics() -> None:
    t = Topics("gh-x")
    assert t.telemetry == "course/gh-x/greenhouse/telemetry"
    assert t.predict == "course/gh-x/greenhouse/twin/predict"
    assert t.sim_truth == "course/gh-x/greenhouse/sim/truth"
    assert len(t.all()) == 11


def test_settings_env_file(tmp_path: Path, monkeypatch) -> None:
    f = tmp_path / ".env"
    f.write_text('# c\nTEAM_ID="gh-abc"\nMQTT_PORT=1999\nSIM_SPEED=2.5\n', encoding="utf-8")
    assert parse_env_file(f)["TEAM_ID"] == "gh-abc"
    monkeypatch.delenv("TEAM_ID", raising=False)
    monkeypatch.setenv("SIM_SEED", "7")
    s = Settings.load(f)
    assert (s.team_id, s.mqtt_port, s.sim_speed, s.sim_seed) == ("gh-abc", 1999, 2.5, 7)


def test_clock_batch() -> None:
    c = SimClock(1000, speed=0)
    for _ in range(10):
        c.sleep_until_next(1.0)
    assert c.now_ms() == 11000


def test_new_id() -> None:
    i = new_id("dash")
    assert i.startswith("dash-") and len(i) == 11
