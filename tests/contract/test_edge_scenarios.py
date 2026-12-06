"""Replay every row of the scenario table in contracts/edge_logic.md against the Python edge.

The same table is the acceptance spec for the ESP32 firmware (T04), so both edges behave identically.
"""

from __future__ import annotations

import json
import re
from datetime import UTC, datetime
from pathlib import Path

import pytest

from ghdt.common.interfaces import SensorReadings
from ghdt.common.schemas import validate
from ghdt.edge.logic import EdgeLogic

TABLE = Path(__file__).resolve().parents[2] / "contracts" / "edge_logic.md"
DEFAULTS = {"temp": 22.0, "hum": 60.0, "soil": 50.0, "lux": 10000, "t_out": 20.0, "h_out": 60.0}
COLS = ["id", "given", "steps", "act", "mode", "fallback", "safety", "last_cmd"]


def load_rows() -> list[dict[str, str]]:
    """Parse the markdown scenario table (rows whose first cell looks like E01)."""
    rows = []
    for line in TABLE.read_text(encoding="utf-8").splitlines():
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if len(cells) == len(COLS) and re.fullmatch(r"E\d+", cells[0]):
            rows.append(dict(zip(COLS, cells, strict=True)))
    return rows


ROWS = load_rows()


def test_table_has_enough_rows() -> None:
    assert len(ROWS) >= 12


def _sample(t0: int, t: float, args: str) -> SensorReadings:
    v: dict = dict(DEFAULTS)
    for kv in args.split():
        k, val = kv.split("=")
        v[k] = None if val == "null" else float(val)
    return SensorReadings(
        ts=t0 + int(t * 1000), temp=v["temp"], hum=v["hum"],
        soil_raw=int(round(3000 - 18 * v["soil"])), lux=int(v["lux"]), t_out=v["t_out"], h_out=v["h_out"],
    )


@pytest.mark.parametrize("row", ROWS, ids=[r["id"] for r in ROWS])
def test_edge_scenario(row: dict[str, str]) -> None:
    given = dict(kv.split("=") for kv in row["given"].split())
    t0 = int(datetime(2026, 6, 15, int(given["hour"]), tzinfo=UTC).timestamp() * 1000)
    edge = EdgeLogic(mode=given["mode"])
    state = None
    for step in [s.strip() for s in row["steps"].split(";")]:
        m = re.fullmatch(r"([SCH])@(\d+(?:\.\d+)?)\s*(.*)", step)
        assert m, f"bad step {step!r}"
        kind, t, rest = m.group(1), float(m.group(2)), m.group(3)
        ts = t0 + int(t * 1000)
        if kind == "S":
            tel, alarms = edge.on_sample(_sample(t0, t, rest))
            validate("telemetry", tel)
            for a in alarms:
                validate("alarm", a)
        elif kind == "C":
            cmd = {"v": 1, "id": "s" + row["id"], "ts": ts, **json.loads(rest)}
            state = edge.on_command(ts, cmd)
            validate("state", state)
        else:
            edge.on_twin_heartbeat(ts)

    act = edge.actuators
    assert f"{act.fan}/{act.heater}/{act.pump}/{act.grow}" == row["act"]
    assert edge.mode == row["mode"]
    assert edge.fallback == (row["fallback"] == "true")
    expected_safety = [] if row["safety"] == "-" else row["safety"].split(",")
    assert edge.safety == expected_safety
    if row["last_cmd"] != "-":
        assert state is not None
        lc = state["last_cmd"]
        if row["last_cmd"] == "ok":
            assert lc["accepted"] is True and lc["reason"] is None
        else:
            assert lc["accepted"] is False
            assert lc["reason"].startswith(row["last_cmd"].removeprefix("rej:"))
