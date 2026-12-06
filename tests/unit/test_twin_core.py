"""Twin core tests (T03 step 6): model, Kalman filter, forecast, metrics."""

from __future__ import annotations

import math

import numpy as np
import pytest

from ghdt.twin.forecast import ExogenousEstimator, forecast, sun_shape
from ghdt.twin.kf import ScalarKF
from ghdt.twin.metrics import MaturedForecastLedger, RollingRMSE
from ghdt.twin.model import ModelParams, equilibrium, load_config, load_params, simulate, step_zoh

P = ModelParams(tau=800.0, c_f=3.0, k_h=0.012, g_l=1.5e-4, b=0.0002)
T0 = 1_781_503_200_000


def euler(t: float, dt: float, u_fan: float, u_heater: float, t_out: float, lux: float,
          p: ModelParams) -> float:
    h = 0.01
    for _ in range(int(round(dt / h))):
        a = (1 + p.c_f * u_fan) / p.tau
        t += h * (a * (t_out - t) + p.k_h * u_heater + p.g_l * lux / 1000 + p.b)
    return t


@pytest.mark.parametrize(("u_fan", "u_heater", "lux"), [(0, 0, 0), (1, 0, 20000), (0, 1, 5000), (1, 1, 0)])
def test_twin_zoh_matches_fine_euler(u_fan: int, u_heater: int, lux: float) -> None:
    exact = step_zoh(24.0, 60.0, u_fan, u_heater, 18.0, lux, P)
    approx = euler(24.0, 60.0, u_fan, u_heater, 18.0, lux, P)
    assert abs(exact - approx) < 1e-3


def test_twin_fan_never_below_outside() -> None:
    rng = np.random.default_rng(0)
    for _ in range(1000):
        p = ModelParams(tau=rng.uniform(200, 3000), c_f=rng.uniform(0, 6), k_h=rng.uniform(0, 0.03),
                        g_l=rng.uniform(0, 5e-4), b=rng.uniform(0, 1e-3))
        t_out = rng.uniform(-5, 40)
        t = t_out + rng.uniform(0, 15)
        dt = rng.uniform(1, 3600)
        new = step_zoh(t, dt, 1, rng.integers(0, 2), t_out, rng.uniform(0, 60000), p)
        assert new >= t_out - 1e-9


def test_twin_steady_state_is_t_eq() -> None:
    t_eq = equilibrium(0, 1, 15.0, 3000, P)
    assert step_zoh(15.0, 1e6, 0, 1, 15.0, 3000, P) == pytest.approx(t_eq, abs=1e-9)
    assert step_zoh(t_eq, 300, 0, 1, 15.0, 3000, P) == pytest.approx(t_eq, abs=1e-12)


def test_twin_simulate_irregular_sampling() -> None:
    ts = [T0, T0 + 5000, T0 + 12_000, T0 + 72_000]
    inputs = [(0, 1, 15.0, 0)] * 4
    out = simulate(20.0, ts, inputs, P)
    direct = step_zoh(20.0, 72.0, 0, 1, 15.0, 0, P)  # ZOH composes exactly
    assert out[-1] == pytest.approx(direct, abs=1e-9)


def test_twin_kf_tracks_truth() -> None:
    rng = np.random.default_rng(1)
    n, dt = 2000, 5.0
    truth = np.empty(n)
    truth[0] = 20.0
    inputs = []
    for i in range(n):
        u = (int((i // 300) % 2 == 1), int((i // 450) % 2 == 1), 18 + 3 * math.sin(i / 500), 4000.0)
        inputs.append(u)
        if i:
            truth[i] = step_zoh(truth[i - 1], dt, *inputs[i - 1], P)
    meas = truth + rng.normal(0, 0.15, n)
    kf = ScalarKF(P, q=1e-4, r=0.09)
    est = []
    for i in range(n):
        if i:
            kf.predict(dt, inputs[i - 1])
        kf.update(float(meas[i]))
        est.append(kf.x)
    err = np.array(est[100:]) - truth[100:]
    assert math.sqrt(np.mean(err**2)) < 0.15


def test_twin_kf_null_and_gap() -> None:
    kf = ScalarKF(P, q=1e-4, r=0.09)
    assert kf.predict(5, (0, 0, 15, 0)) is None  # not initialised yet
    kf.update(20.0)
    kf.predict(5, (0, 0, 15, 0))
    p_before = kf.P
    assert kf.update(None) is None and kf.innovation is None
    assert kf.P == p_before  # a failed read changes nothing
    kf.predict(120, (0, 0, 15, 0))
    assert kf.P == 1.0  # gap reset
    innov = kf.update(30.0)
    assert innov is not None and kf.x > 25  # trusts the measurement after a gap


def make_estimator(n: int = 200, slope_c_per_h: float = 1.0, lux: float = 6000) -> ExogenousEstimator:
    est = ExogenousEstimator()
    for i in range(n):
        ts = T0 + i * 5000
        est.update(ts, 20.0 + slope_c_per_h * (i * 5) / 3600, lux)
    return est


def test_twin_forecast_shape_and_values() -> None:
    est = make_estimator()
    start = T0 + 199 * 5000
    traj = forecast(25.0, start, {"fan": 0, "heater": 0}, est, P)
    assert len(traj) == 31
    assert traj[0] == [start, 25.0]
    assert traj[-1][0] == start + 1_800_000
    assert all(b[0] - a[0] == 60_000 for a, b in zip(traj, traj[1:], strict=False))
    fan = forecast(25.0, start, {"fan": 1}, est, P)
    assert fan[-1][1] < traj[-1][1]


def test_twin_exogenous_slope_clipped() -> None:
    est = make_estimator(slope_c_per_h=10.0)
    assert est.slope() == pytest.approx(2.0 / 3600)
    assert make_estimator(slope_c_per_h=1.0).slope() == pytest.approx(1.0 / 3600, rel=1e-6)


def test_twin_exogenous_windows_and_sun() -> None:
    est = make_estimator(n=200, lux=1000)
    est.update(T0 + 200 * 5000, None, 7000)
    assert 1000 < est.lux_mean() < 7000  # 5-min window, null T_out skipped
    assert sun_shape(T0 + 7 * 3_600_000) == pytest.approx(1.0)  # 13:00 UTC
    assert sun_shape(T0 - 3 * 3_600_000) == 0.0


def test_twin_rolling_rmse_bounded() -> None:
    r = RollingRMSE(maxlen=3)
    assert r.value() is None
    for e in [10, 1, -1, 1]:
        r.add(e)
    assert r.count == 3 and r.value() == pytest.approx(1.0)


def test_twin_ledger_matches_within_tolerance() -> None:
    led = MaturedForecastLedger(h_s=1800, tol_ms=5000)
    for i in range(10):
        led.add(T0 + i * 5000, 20.0 + i)
    h = 1_800_000
    assert led.match(T0 + h - 10_000, 20.0) is None  # nothing matured yet
    assert led.match(T0 + h + 1000, 21.5) == 20.0  # closest target (issued at T0) within 5 s
    assert led.match(T0 + h + 5000, 22.0) == 21.0  # exact target of the second forecast
    assert led.match(T0 + h + 100_000, 25.0) is None  # all remaining targets are stale -> dropped
    assert led.pending == 0
    assert led.count == 2
    assert led.rmse() == pytest.approx(math.sqrt((1.5**2 + 1.0**2) / 2))


def test_twin_ledger_drops_stale() -> None:
    led = MaturedForecastLedger(h_s=60, tol_ms=5000)
    led.add(T0, 1.0)
    assert led.match(T0 + 120_000, 1.0) is None
    assert led.pending == 0


def test_twin_params_json_defaults() -> None:
    cfg = load_config()
    p = load_params()  # defaults until T06 calibrates them; then the fitted values
    assert p.tau > 0 and p.c_f >= 0 and p.k_h >= 0
    assert set(cfg["kf"]) == {"q", "r"} and cfg["kf"]["r"] == 0.09
    assert cfg["horizon_s"] == 1800
    assert cfg["controller"]["fan"]["on_f"] == 29.0
