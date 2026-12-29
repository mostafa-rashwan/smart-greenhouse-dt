"""Identify the twin parameters θ = {τ, c_f, k_h, g_l, b} from telemetry only (section 6.7).

Why: the twin must learn the greenhouse from what the device publishes, never from the hidden
simulator. Two steps:
  1. Equation-error linear least squares on smoothed dT/dt gives a quick initial guess.
  2. Output-error fit: simulate the twin model over each training experiment with the measured inputs
     and minimise (simulated − measured) with scipy `least_squares` (soft-L1 loss, bounds, 5 starts).
Standard errors come from the Jacobian: cov = s²·(JᵀJ)⁻¹.
Then the Kalman filter's process noise q is chosen by maximum likelihood of the innovations on the training
runs: the filter should be exactly as unsure about its model as the measurements show it to be.
"""

from __future__ import annotations

import csv
import hashlib
import math
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from scipy.optimize import least_squares

from ghdt.twin.kf import ScalarKF
from ghdt.twin.model import ModelParams

NAMES = ("tau", "c_f", "k_h", "g_l", "b")
LOWER = np.array([60.0, 0.0, 0.0, 0.0, -0.01])
UPPER = np.array([7200.0, 20.0, 0.1, 0.01, 0.01])
FIT_STEP_MS = 30_000  # output-error fit on a 30-s grid (exact ZOH makes this lossless for the model)


@dataclass
class Dataset:
    """Telemetry arrays of one experiment (null indoor temperature rows already dropped)."""

    name: str
    ts: np.ndarray  # int64 ms
    temp: np.ndarray
    fan: np.ndarray
    heater: np.ndarray
    t_out: np.ndarray
    lux: np.ndarray
    sha: str = ""


@dataclass
class FitResult:
    """Fitted parameters with uncertainty and residual statistics."""

    params: ModelParams
    se: dict[str, float]
    rmse: dict[str, float]
    cost: float
    init: ModelParams
    starts: int
    extra: dict = field(default_factory=dict)


def _fill(values: list[float | None]) -> np.ndarray:
    """Forward/backward fill missing values (failed outdoor reads)."""
    arr = np.array([np.nan if v is None else v for v in values], dtype=float)
    idx = np.where(~np.isnan(arr))[0]
    if idx.size == 0:
        return np.zeros_like(arr)
    return np.interp(np.arange(arr.size), idx, arr[idx])


def load_dataset(path: str | Path) -> Dataset:
    """Read a telemetry CSV (never a *_truth.csv) and drop rows whose indoor temperature is null."""
    path = Path(path)
    if path.stem.endswith("_truth"):
        raise ValueError("the fitter must not read truth files")
    raw = path.read_bytes()
    rows = list(csv.DictReader(raw.decode("utf-8").splitlines()))

    def num(r: dict, k: str) -> float | None:
        return float(r[k]) if r.get(k, "") != "" else None

    t_out = _fill([num(r, "t_out") for r in rows])
    keep = [i for i, r in enumerate(rows) if r["temp"] != ""]
    return Dataset(
        name=path.stem,
        ts=np.array([int(rows[i]["ts"]) for i in keep], dtype=np.int64),
        temp=np.array([float(rows[i]["temp"]) for i in keep]),
        fan=np.array([float(rows[i]["act_fan"]) for i in keep]),
        heater=np.array([float(rows[i]["act_heater"]) for i in keep]),
        t_out=t_out[keep],
        lux=np.array([float(rows[i]["lux"]) for i in keep]),
        sha=hashlib.sha256(raw).hexdigest()[:12],
    )


def resample(ds: Dataset, step_ms: int = FIT_STEP_MS) -> Dataset:
    """Keep the first sample of every `step_ms` bucket (inputs are piecewise constant anyway)."""
    bucket = (ds.ts - ds.ts[0]) // step_ms
    _, first = np.unique(bucket, return_index=True)
    return Dataset(ds.name, ds.ts[first], ds.temp[first], ds.fan[first], ds.heater[first],
                   ds.t_out[first], ds.lux[first], ds.sha)


def simulate_fast(theta: np.ndarray, ds: Dataset, t0: float | None = None) -> np.ndarray:
    """Vector-friendly ZOH simulation of the twin model (same equations as `twin.model.step_zoh`)."""
    tau, c_f, k_h, g_l, b = theta
    dt = np.diff(ds.ts) / 1000.0
    a = (1.0 + c_f * ds.fan[:-1]) / tau
    t_eq = ds.t_out[:-1] + (k_h * ds.heater[:-1] + g_l * ds.lux[:-1] / 1000.0 + b) / a
    phi = np.exp(-a * dt)
    out = np.empty(ds.ts.size)
    t = float(ds.temp[:3].mean()) if t0 is None else t0
    out[0] = t
    for i in range(dt.size):  # recursion: cheap scalar loop over precomputed arrays
        t = t_eq[i] + (t - t_eq[i]) * phi[i]
        out[i + 1] = t
    return out


def equation_error(datasets: list[Dataset], window: int = 12) -> ModelParams:
    """Initial guess from linear LS on smoothed finite differences dT/dt."""
    rows, ys = [], []
    for ds in datasets:
        k = np.ones(window) / window
        temp = np.convolve(ds.temp, k, mode="valid")
        ts = np.convolve(ds.ts / 1000.0, k, mode="valid")
        lo = window // 2
        hi = lo + temp.size
        step = window
        idx = np.arange(0, temp.size - step, step)
        dTdt = (temp[idx + step] - temp[idx]) / (ts[idx + step] - ts[idx])
        tm = temp[idx]
        t_out = ds.t_out[lo:hi][idx]
        fan = ds.fan[lo:hi][idx]
        heat = ds.heater[lo:hi][idx]
        lux = ds.lux[lo:hi][idx] / 1000.0
        rows.append(np.column_stack([t_out - tm, fan * (t_out - tm), heat, lux, np.ones_like(tm)]))
        ys.append(dTdt)
    x = np.vstack(rows)
    y = np.concatenate(ys)
    coef, *_ = np.linalg.lstsq(x, y, rcond=None)
    inv_tau = max(coef[0], 1.0 / 7200)
    tau = 1.0 / inv_tau
    guess = np.array([tau, coef[1] * tau, coef[2], coef[3], coef[4]])
    guess = np.clip(guess, LOWER + 1e-9, UPPER - 1e-9)
    return ModelParams(*map(float, guess))


def _residuals(theta: np.ndarray, sets: list[Dataset]) -> np.ndarray:
    return np.concatenate([simulate_fast(theta, ds) - ds.temp for ds in sets])


def fit_output_error(datasets: list[Dataset], init: ModelParams | None = None, starts: int = 5,
                     seed: int = 0) -> FitResult:
    """Multi-start bounded soft-L1 output-error fit; returns the best start."""
    sets = [resample(ds) for ds in datasets]
    init = init or equation_error(datasets)
    rng = np.random.default_rng(seed)
    x0s = [np.array([getattr(init, n) for n in NAMES])]
    defaults = np.array([600.0, 2.0, 0.01, 1e-4, 0.0])
    x0s.append(defaults)
    lo = np.array([200.0, 0.5, 0.002, 0.0, -1e-3])  # plausible ranges for the random starts
    hi = np.array([3000.0, 6.0, 0.03, 5e-4, 1e-3])
    while len(x0s) < starts:
        x0s.append(rng.uniform(lo, hi))
    best = None
    for x0 in x0s:
        x0 = np.clip(x0, LOWER + 1e-9, UPPER - 1e-9)
        res = least_squares(_residuals, x0, args=(sets,), bounds=(LOWER, UPPER), loss="soft_l1",
                            f_scale=0.5, x_scale=np.array([300.0, 1.0, 0.005, 1e-4, 1e-4]), max_nfev=300)
        if best is None or res.cost < best.cost:
            best = res
    assert best is not None
    theta = best.x
    r = _residuals(theta, sets)
    m, p = r.size, theta.size
    s2 = float(r @ r) / max(1, m - p)
    jac = best.jac
    try:
        cov = s2 * np.linalg.inv(jac.T @ jac)
        se = {n: float(math.sqrt(max(cov[i, i], 0.0))) for i, n in enumerate(NAMES)}
    except np.linalg.LinAlgError:
        se = {n: float("nan") for n in NAMES}
    per = {}
    for ds in sets:
        e = simulate_fast(theta, ds) - ds.temp
        per[ds.name] = float(np.sqrt(np.mean(e**2)))
    return FitResult(ModelParams(*map(float, theta)), se, per, float(best.cost), init, len(x0s))


def innovation_nll(ds: Dataset, params: ModelParams, q: float, r: float) -> float:
    """Mean negative log-likelihood of the one-step errors: 0.5 * (ln S + v^2 / S), with S = P + R.

    Too small a q makes the filter overconfident (errors v much larger than S predicts); too large a q makes
    it follow the sensor noise. Both raise the value.
    """
    kf = ScalarKF(params, q=q, r=r)
    total, n = 0.0, 0
    for i in range(ds.ts.size):
        if i:
            dt = (ds.ts[i] - ds.ts[i - 1]) / 1000.0
            kf.predict(dt, (ds.fan[i - 1], ds.heater[i - 1], ds.t_out[i - 1], ds.lux[i - 1]))
        s = kf.P + kf.r
        v = kf.update(float(ds.temp[i]))
        if v is not None:
            total += 0.5 * (math.log(s) + v * v / s)
            n += 1
    return total / n


def tune_q(
    datasets: list[Dataset], params: ModelParams, r: float, grid: np.ndarray | None = None
) -> tuple[float, dict[float, float]]:
    """Pick the KF process noise q (log grid 1e-6..1e-2) that best explains the innovations of all runs."""
    grid = np.logspace(-6, -2, 9) if grid is None else grid
    scores = {
        float(q): float(np.mean([innovation_nll(ds, params, float(q), r) for ds in datasets])) for q in grid
    }
    return min(scores, key=scores.__getitem__), scores
