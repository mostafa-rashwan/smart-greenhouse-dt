"""Unit tests for the Python edge: telemetry, alarms, state publishing and precedence."""

from __future__ import annotations

from ghdt.common.interfaces import SensorReadings
from ghdt.common.schemas import validate
from ghdt.edge.logic import EdgeLogic, soil_percent

T0 = 1_781_503_200_000  # 2026-06-15 06:00:00 UTC


def reading(t_s: float, temp: float | None = 22.0, soil_raw: int = 2100, lux: int = 10000) -> SensorReadings:
    return SensorReadings(ts=T0 + int(t_s * 1000), temp=temp, hum=60.0, soil_raw=soil_raw, lux=lux,
                          t_out=20.0, h_out=60.0)


def cmd(t_s: float, **body) -> dict:
    return {"v": 1, "id": "c1", "ts": T0 + int(t_s * 1000), **body}


def test_edge_soil_percent() -> None:
    assert soil_percent(3000) == 0.0
    assert soil_percent(1200) == 100.0
    assert soil_percent(4095) == 0.0
    assert soil_percent(0) == 100.0
    assert soil_percent(2100) == 50.0


def test_edge_telemetry_valid_and_seq() -> None:
    e = EdgeLogic()
    t1, _ = e.on_sample(reading(0))
    t2, _ = e.on_sample(reading(5, temp=None))
    validate("telemetry", t1)
    validate("telemetry", t2)
    assert (t1["seq"], t2["seq"]) == (0, 1)
    assert t2["temp"] is None


def test_edge_overheat_alarm_rate_limited() -> None:
    e = EdgeLogic(mode="manual")
    codes = []
    for i in range(0, 125, 5):
        _, alarms = e.on_sample(reading(i, temp=36.0))
        codes += [a["code"] for a in alarms]
        for a in alarms:
            validate("alarm", a)
    assert codes.count("OVERHEAT") == 3  # t = 0, 60, 120


def test_edge_sensor_fail_alarm_after_three_nulls() -> None:
    e = EdgeLogic(mode="manual")
    seen = []
    for i in range(3):
        _, alarms = e.on_sample(reading(i * 5, temp=None))
        seen.append([a["code"] for a in alarms])
    assert seen == [[], [], ["SENSOR_FAIL"]]
    e.on_sample(reading(15, temp=22.0))
    assert "SENSOR_FAIL_SAFE" not in e.safety


def test_edge_watchdog_alarm_and_recovery() -> None:
    e = EdgeLogic(mode="twin")
    e.on_twin_heartbeat(T0)
    _, alarms = e.on_sample(reading(31))
    assert e.fallback and [a["code"] for a in alarms] == ["TWIN_OFFLINE"]
    e.on_twin_heartbeat(T0 + 32_000)
    assert not e.fallback


def test_edge_state_periodic_and_on_change() -> None:
    e = EdgeLogic()
    assert e.pop_state_if_due(T0) is not None  # first state
    e.on_sample(reading(5))
    assert e.pop_state_if_due(T0 + 5000) is None  # nothing changed
    e.on_sample(reading(10, temp=31.0))  # fan turns on
    s = e.pop_state_if_due(T0 + 10_000)
    assert s is not None and s["act"]["fan"] == 1
    validate("state", s)
    assert e.pop_state_if_due(T0 + 69_000) is None
    assert e.pop_state_if_due(T0 + 70_000) is not None  # 60 s heartbeat


def test_edge_every_command_returns_state() -> None:
    e = EdgeLogic()
    s = e.on_command(T0, cmd(0, src="dashboard", set={"grow": 60}))
    validate("state", s)
    assert s["mode"] == "manual" and s["act"]["grow"] == 60
    assert s["last_cmd"] == {"id": "c1", "accepted": True, "reason": None}


def test_edge_twin_mode_command_then_rule_does_not_override() -> None:
    e = EdgeLogic(mode="twin")
    e.on_twin_heartbeat(T0)
    e.on_command(T0 + 1000, cmd(1, src="twin", set={"heater": 1}))
    e.on_sample(reading(5, temp=25.0))  # rules would turn the heater off, but twin mode holds it
    assert e.actuators.heater == 1


def test_edge_pump_manual_lockout_resets_request() -> None:
    e = EdgeLogic(mode="manual")
    e.on_command(T0, cmd(0, src="dashboard", set={"pump": 1}))
    e.on_sample(reading(30))
    assert e.actuators.pump == 0 and "PUMP_LOCKOUT" in e.safety
    e.on_sample(reading(95))
    assert e.actuators.pump == 0 and e.safety == []  # request was reset, pump stays off
