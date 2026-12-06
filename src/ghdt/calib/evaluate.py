"""Offline twin evaluation on validation data (section 6.7 metrics).

Why: this replays telemetry through the same chain the live twin uses (Kalman filter -> forecast ->
matured-forecast ledger) and reports how well the twin predicts:
  - rmse_1step: one-step (5 s) prediction error, i.e. the Kalman innovation;
  - rmse_sim: open-loop simulation from the first sample with measured inputs (no corrections at all);
  - rmse_h at 5, 10, 15, 30, 45, 60 min: matured forecasts vs what was later measured;
  - bias and max error of the 30-min forecast;
  - rmse_30min_live: the 30-min error of the *live* twin, obtained by replaying the telemetry through the
    real `TwinEngine` (its forecast follows the active controller inside the horizon, T11); this is the
    number the dashboards show and the one compared with the < 1.0 °C target;
  - a diagnostic split of the held-actuator 30-min error: windows where the actuators stayed the same vs
    windows where a controller switched them (a held-actuator forecast cannot foresee a switch inside the
    horizon), and the 30-min error when the forecast is
    given the actuators that were actually applied ("known inputs", a pure model-fidelity measure).
Telemetry only; never the simulator's truth.
"""

from __future__ import annotations

import csv
import math
from pathlib import Path

import numpy as np

from ghdt.calib.fit import Dataset, load_dataset, simulate_fast
from ghdt.twin.forecast import ExogenousEstimator, forecast
from ghdt.twin.kf import ScalarKF
from ghdt.twin.metrics import MaturedForecastLedger, RollingRMSE
from ghdt.twin.model import ModelParams

HORIZONS = (300, 600, 900, 1800, 2700, 3600)


def run_pipeline(
    ds: Dataset,
    params: ModelParams,
    q: float,
    r: float,
    horizons: tuple[int, ...] = HORIZONS,
    forecast_every: int = 1,
    clear_sky: bool = False,
) -> dict:
    """Replay `ds` through KF + forecast + ledgers. Returns metrics and per-sample series."""
    kf = ScalarKF(params, q=q, r=r)
    est = ExogenousEstimator(clear_sky=clear_sky)
    h_max = max(horizons)
    ledgers = {h: MaturedForecastLedger(h_s=h, maxlen=10**9) for h in horizons}
    one_step = RollingRMSE(maxlen=10**9)
    errors_main: list[float] = []
    n = ds.ts.size
    t_est = np.full(n, np.nan)
    matured_30 = np.full(n, np.nan)
    for i in range(n):
        ts = int(ds.ts[i])
        if i:
            dt = (ts - int(ds.ts[i - 1])) / 1000.0
            kf.predict(dt, (ds.fan[i - 1], ds.heater[i - 1], ds.t_out[i - 1], ds.lux[i - 1]))
        innov = kf.update(float(ds.temp[i]))
        if innov is not None:
            one_step.add(innov)
        est.update(ts, float(ds.t_out[i]), float(ds.lux[i]))
        t_est[i] = kf.x
        for h, led in ledgers.items():
            pred = led.match(ts, float(ds.temp[i]))
            if h == 1800 and pred is not None:
                matured_30[i] = pred
                errors_main.append(pred - float(ds.temp[i]))
        if i % forecast_every == 0:
            traj = forecast(kf.x, ts, {"fan": ds.fan[i], "heater": ds.heater[i]}, est, params, h_s=h_max)
            for h, led in ledgers.items():
                led.add(ts, traj[h // 60][1])
    err = np.array(errors_main)
    steady, switched = _split_by_switching(ds, matured_30)
    return {
        "rmse_30_steady": steady,
        "rmse_30_switched": switched,
        "rmse_1step": one_step.value(),
        "rmse_h": {h: (led.rmse() if led.rmse() is not None else math.nan) for h, led in ledgers.items()},
        "n_h": {h: led.count for h, led in ledgers.items()},
        "bias_30": float(err.mean()) if err.size else math.nan,
        "max_30": float(np.abs(err).max()) if err.size else math.nan,
        "t_est": t_est,
        "matured_30": matured_30,
    }


def _rmse(x: np.ndarray) -> float:
    return float(np.sqrt(np.mean(x**2))) if x.size else math.nan


def _split_by_switching(ds: Dataset, matured: np.ndarray, h_ms: int = 1_800_000) -> tuple[float, float]:
    """30-min RMSE where fan/heater stayed constant over the horizon vs where they switched."""
    idx = np.where(~np.isnan(matured))[0]
    if idx.size == 0:
        return math.nan, math.nan
    act = ds.fan * 2 + ds.heater
    changes = np.concatenate([[0], np.cumsum(np.diff(act) != 0)])
    start = np.searchsorted(ds.ts, ds.ts[idx] - h_ms)
    switched = changes[idx] != changes[start]
    err = matured[idx] - ds.temp[idx]
    return _rmse(err[~switched]), _rmse(err[switched])


def known_input_rmse(
    ds: Dataset, t_est: np.ndarray, params: ModelParams, h_s: int = 1800, every: int = 6
) -> float:
    """30-min forecast RMSE when the forecast uses the actuators/outdoor data that really followed."""
    theta = np.array([params.tau, params.c_f, params.k_h, params.g_l, params.b])
    errs = []
    for i in range(0, ds.ts.size, every):
        j = int(np.searchsorted(ds.ts, ds.ts[i] + h_s * 1000))
        if j >= ds.ts.size or abs(int(ds.ts[j]) - int(ds.ts[i]) - h_s * 1000) > 5000:
            continue
        seg = Dataset(
            ds.name,
            ds.ts[i : j + 1],
            ds.temp[i : j + 1],
            ds.fan[i : j + 1],
            ds.heater[i : j + 1],
            ds.t_out[i : j + 1],
            ds.lux[i : j + 1],
        )
        errs.append(simulate_fast(theta, seg, t0=float(t_est[i]))[-1] - float(ds.temp[j]))
    return _rmse(np.array(errs))


def open_loop_rmse(ds: Dataset, params: ModelParams) -> float:
    """RMSE of a pure model simulation (no Kalman correction) over the whole dataset."""
    theta = np.array([params.tau, params.c_f, params.k_h, params.g_l, params.b])
    sim = simulate_fast(theta, ds)
    return float(np.sqrt(np.mean((sim - ds.temp) ** 2)))


def live_replay(path: Path, params_path: Path | None = None) -> dict:
    """Replay a telemetry CSV through the live `TwinEngine`; matured 30-min forecasts as published.

    Returns rmse/n and, aligned with `load_dataset(path)` (rows with a temperature), the KF estimate and the
    forecast made 30 min earlier for each sample (NaN when none matured).
    """
    from ghdt.twin.engine import TwinEngine
    from ghdt.twin.model import PARAMS_PATH

    eng = TwinEngine(params_path or PARAMS_PATH, validate_out=False)
    est, matured, errs = [], [], []
    with Path(path).open(encoding="utf-8") as f:
        for r in csv.DictReader(f):

            def num(k: str, r: dict = r) -> float | None:
                return float(r[k]) if r.get(k, "") != "" else None

            tel = {
                "ts": int(r["ts"]),
                "seq": int(r["seq"]),
                "temp": num("temp"),
                "soil": num("soil"),
                "lux": num("lux"),
                "t_out": num("t_out"),
                "mode": r["mode"],
                "fallback": r["fallback"] == "True",
                "act": {k: int(float(r[f"act_{k}"])) for k in ("fan", "heater", "pump", "grow")},
            }
            pred, _, _ = eng.on_telemetry(tel)
            if tel["temp"] is None:
                continue
            fn = None if pred is None else pred["t_pred_h_for_now"]
            est.append(math.nan if pred is None else pred["t_est"])
            matured.append(math.nan if fn is None else fn)
            if fn is not None:
                errs.append(fn - tel["temp"])
    e = np.array(errs)
    return {"rmse": _rmse(e), "n": int(e.size), "t_est": np.array(est), "matured_30": np.array(matured)}


def evaluate(
    paths: list[Path],
    params: ModelParams,
    q: float,
    r: float,
    clear_sky: bool = False,
    keep: dict | None = None,
    live: bool = True,
) -> list[dict]:
    """Metrics rows for each dataset path (`keep[name]` receives the pipeline output for plotting)."""
    rows = []
    for path in paths:
        ds = load_dataset(path)
        out = run_pipeline(ds, params, q, r, clear_sky=clear_sky)
        lv = live_replay(path) if live else None
        if keep is not None:
            keep[ds.name] = (ds, out, lv)
        row = {
            "dataset": ds.name,
            "samples": int(ds.ts.size),
            "rmse_1step": out["rmse_1step"],
            "rmse_sim": open_loop_rmse(ds, params),
        }
        for h in HORIZONS:
            row[f"rmse_h_{h // 60}min"] = out["rmse_h"][h]
        row.update(
            {
                "bias_30min": out["bias_30"],
                "max_err_30min": out["max_30"],
                "n_30min": out["n_h"][1800],
                "rmse_30min_no_switch": out["rmse_30_steady"],
                "rmse_30min_switch": out["rmse_30_switched"],
                "rmse_30min_known_inputs": known_input_rmse(ds, out["t_est"], params),
                "rmse_30min_live": lv["rmse"] if lv else math.nan,
            }
        )
        rows.append(row)
    return rows


def write_tables(rows: list[dict], md_path: Path, csv_path: Path, note: str = "") -> None:
    """Write the metrics as markdown and CSV."""
    md_path.parent.mkdir(parents=True, exist_ok=True)
    cols = list(rows[0].keys())
    with csv_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)

    def fmt(v: object) -> str:
        return f"{v:.3f}" if isinstance(v, float) else str(v)

    lines = [
        "# Twin validation metrics (°C)",
        "",
        note,
        "",
        "| " + " | ".join(cols) + " |",
        "|" + "---|" * len(cols),
    ]
    lines += ["| " + " | ".join(fmt(r[c]) for c in cols) + " |" for r in rows]
    lines += [
        "",
        "Target: 30-min forecast RMSE < 1.0 °C on E5 and E6, judged on `rmse_30min_live` (the live twin,",
        "whose forecast follows the active controller). `rmse_h_*` hold the actuators constant over the",
        "horizon and are kept as a diagnostic (`*_no_switch` / `*_switch` split them by whether a",
        "controller switched).",
    ]
    md_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
