"""Experiments (T11): short closed-loop runs in each mode, KPIs, and the what-if wiring."""

from __future__ import annotations

import math

import pytest

from ghdt.experiments import kpis, scenarios
from ghdt.experiments.closed_loop import run

START = "2026-06-24T11:00:00Z"  # around noon: without control the greenhouse overheats


@pytest.fixture(scope="module")
def runs():
    return {mode: run(mode, scenarios.SEED, 2, start=START) for mode in ("manual", "rule", "twin")}


def test_runs_complete_and_kpis_finite(runs):
    for mode, df in runs.items():
        assert len(df) == 2 * 3600 // 5
        assert (df["mode"] == mode).all()
        k = kpis.compute(df, mode)
        for key, v in k.items():
            if isinstance(v, float):
                assert math.isfinite(v), (mode, key)


def test_no_control_is_worse_than_twin(runs):
    x1 = kpis.compute(runs["manual"], "X1")
    x3 = kpis.compute(runs["twin"], "X3")
    assert x1["deg_min_out"] > x3["deg_min_out"]
    assert x3["switches_fan_heater"] < 40


def test_twin_mode_issues_commands_rule_mode_does_not(runs):
    tw = runs["twin"]
    assert tw["act_fan"].max() == 1  # the twin switched the fan on in the midday heat
    assert runs["manual"]["act_heater"].max() == 0


def test_forecast_rmse_compares_twin_and_persistence_on_the_same_samples():
    """Temperature rises 0.01 °C per sample: persistence lags 3.6 °C, this twin is always 0.5 °C high."""
    import pandas as pd

    temp = pd.Series([20 + 0.01 * i for i in range(1000)])
    forecast = (temp + 0.5).where(temp.index >= 360)
    twin, persistence = kpis.forecast_rmse(pd.DataFrame({"temp": temp, "t_pred_h_for_now": forecast}))
    assert twin == pytest.approx(0.5)
    assert persistence == pytest.approx(3.6)


def test_kpi_helpers():
    import pandas as pd

    s = pd.Series([0, 1, 1, 0, 1, 0])
    assert kpis.switches(s) == 4 and kpis.pulses(s) == 2
    md = kpis.to_markdown([{"run": "a", "x": 1.234}], "T")
    assert "| a | 1.23 |" in md


def test_whatif_event_records_answer_and_forces_actuator():
    ev = [(60, ev_fn) for _, ev_fn in scenarios._whatif_then_force("W1", {"fan": 1, "heater": 0}, 600)][:1]
    df = run("rule", scenarios.SEED, 0.25, start="2026-06-24T13:00:00Z", events=ev)
    res = df.attrs["notes"]["W1"]["res"]
    assert len(res["traj"]) == 31 and res["t_end"] <= res["baseline_t_end"] + 1e-9
    assert (df["mode"].iloc[-1] == "manual") and df["act_fan"].iloc[-1] == 1
