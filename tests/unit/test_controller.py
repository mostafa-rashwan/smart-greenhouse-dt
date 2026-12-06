"""Predictive controller (section 6.5): hysteresis, dwell, interlock, pump pattern, grow schedule."""

from __future__ import annotations

from ghdt.twin.controller import PredictiveController
from ghdt.twin.model import load_config

CFG = load_config()["controller"]
OFF = {"fan": 0, "heater": 0, "pump": 0, "grow": 0}
NOON = 12


def run(ctrl, n, f, t, act, soil=60.0, lux=20000.0, hour=NOON, t0=0, step_ms=5000):
    """Apply the controller's wishes immediately (like an obedient edge); return list of acts."""
    hist = []
    for i in range(n):
        f_i = f(i) if callable(f) else f
        t_i = t(i) if callable(t) else t
        soil_i = soil(i) if callable(soil) else soil
        want, _ = ctrl.decide(t0 + i * step_ms, t_i, f_i, soil_i, lux, hour, act)
        act = want
        hist.append(dict(act))
    return hist


def test_fan_no_chattering_inside_band():
    ctrl = PredictiveController(CFG)
    hist = run(ctrl, 2, 30.0, 27.0, dict(OFF))  # F > 29 -> fan on
    assert hist[-1]["fan"] == 1
    hist = run(ctrl, 200, lambda i: 27.5 if i % 2 else 28.5, 27.0, hist[-1], t0=10_000)
    assert all(h["fan"] == 1 for h in hist)  # F never < 27.0 -> stays on, no toggling


def test_fan_off_after_band_and_dwell():
    ctrl = PredictiveController(CFG)
    act = run(ctrl, 1, 30.0, 27.0, dict(OFF))[-1]
    hist = run(ctrl, 40, 26.0, 26.0, act, t0=5000)  # cool immediately, but dwell 120 s holds it
    first_off = next(i for i, h in enumerate(hist) if h["fan"] == 0)
    assert (5000 + first_off * 5000) - 0 >= CFG["fan"]["dwell_s"] * 1000


def test_fan_needs_both_conditions_to_turn_off():
    ctrl = PredictiveController(CFG)
    act = run(ctrl, 1, 30.0, 27.0, dict(OFF))[-1]
    hist = run(ctrl, 60, 26.0, 29.0, act, t0=200_000)  # F low but T >= 28.5
    assert all(h["fan"] == 1 for h in hist)


def test_heater_hysteresis_and_dwell():
    ctrl = PredictiveController(CFG)
    hist = run(ctrl, 1, 16.0, 18.0, dict(OFF))
    assert hist[-1]["heater"] == 1
    hist = run(ctrl, 10, 20.0, 19.0, hist[-1], t0=5000)  # off conditions, but within dwell
    assert all(h["heater"] == 1 for h in hist)
    hist = run(ctrl, 30, 20.0, 19.0, hist[-1], t0=200_000)
    assert hist[-1]["heater"] == 0


def test_interlock_fan_wins():
    ctrl = PredictiveController(CFG)
    want, reasons = ctrl.decide(0, 31.0, 16.0, 60.0, 20000.0, NOON, {**OFF, "heater": 1})
    assert want["fan"] == 1 and want["heater"] == 0
    assert "interlock" in reasons["heater"]


def test_pump_pulse_pattern_soil_30_for_10_min():
    ctrl = PredictiveController(CFG)
    hist = run(ctrl, 120, 22.0, 22.0, dict(OFF), soil=30.0)  # 10 min at 5 s
    on = [i for i, h in enumerate(hist) if h["pump"] == 1]
    starts = [i for i in on if i == 0 or hist[i - 1]["pump"] == 0]
    for s in starts:  # each pulse lasts 10 s = 2 samples
        assert hist[s]["pump"] == 1 and hist[s + 1]["pump"] == 1 and hist[s + 2]["pump"] == 0
    gaps = [(b - a) * 5 for a, b in zip(starts, starts[1:], strict=False)]
    assert all(g >= CFG["pump"]["min_gap_s"] + CFG["pump"]["pulse_s"] for g in gaps)
    assert 4 <= len(starts) <= 6  # 600 s / (10 s + 120 s soak)


def test_pump_latch_band():
    ctrl = PredictiveController(CFG)
    run(ctrl, 1, 22.0, 22.0, dict(OFF), soil=30.0)  # triggers latch
    hist = run(ctrl, 60, 22.0, 22.0, dict(OFF), soil=40.0, t0=200_000)  # 35 <= soil < 45: keep pulsing
    assert any(h["pump"] for h in hist)
    ctrl2 = PredictiveController(CFG)
    hist = run(ctrl2, 60, 22.0, 22.0, dict(OFF), soil=40.0)  # never triggered: no pump
    assert not any(h["pump"] for h in hist)


def test_grow_schedule_and_dwell():
    ctrl = PredictiveController(CFG)
    want, _ = ctrl.decide(0, 22.0, 22.0, 60.0, 3000.0, 8, dict(OFF))
    assert want["grow"] == 80
    want2, _ = ctrl.decide(5000, 22.0, 22.0, 60.0, 9500.0, 8, want)  # bright, but dwell 300 s
    assert want2["grow"] == 80
    want3, _ = ctrl.decide(400_000, 22.0, 22.0, 60.0, 9500.0, 8, want2)
    assert want3["grow"] == 0
    night = PredictiveController(CFG)
    want4, _ = night.decide(0, 22.0, 22.0, 60.0, 0.0, 22, dict(OFF))
    assert want4["grow"] == 0
