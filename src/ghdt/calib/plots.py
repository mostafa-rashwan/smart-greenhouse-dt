"""Calibration and validation figures for the report (150 dpi, labelled axes with units).

Why: the "Modelling and Twin Fidelity" part of the rubric is judged on these pictures: does the
fitted model follow the measurements (E2, E3), how well does the live twin track and predict on
unseen data (E5), and how does the error grow with the forecast horizon.
"""

from __future__ import annotations

from datetime import UTC, datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from ghdt.calib.fit import Dataset, simulate_fast  # noqa: E402
from ghdt.twin.model import ModelParams  # noqa: E402

DPI = 150


def _times(ds: Dataset) -> list[datetime]:
    return [datetime.fromtimestamp(t / 1000, UTC) for t in ds.ts]


def _theta(p: ModelParams) -> np.ndarray:
    return np.array([p.tau, p.c_f, p.k_h, p.g_l, p.b])


def plot_fit(ds: Dataset, p: ModelParams, path: Path, title: str) -> None:
    """Measured vs simulated temperature with actuator bands."""
    sim = simulate_fast(_theta(p), ds)
    t = _times(ds)
    fig, ax = plt.subplots(figsize=(9, 4))
    ax.plot(t, ds.temp, ".", ms=2, color="0.5", label="measured (DHT22)")
    ax.plot(t, sim, "-", lw=1.6, color="tab:blue", label="twin model (open loop)")
    ax.plot(t, ds.t_out, "--", lw=1, color="tab:green", label="outdoor T")
    ymin = min(ds.temp.min(), ds.t_out.min()) - 1
    ax.fill_between(t, ymin, ymin + 0.6, where=ds.heater > 0, color="tab:red", alpha=0.4,
                    label="heater ON", step="post")
    ax.fill_between(t, ymin + 0.7, ymin + 1.3, where=ds.fan > 0, color="tab:cyan", alpha=0.5,
                    label="fan ON", step="post")
    rmse = float(np.sqrt(np.mean((sim - ds.temp) ** 2)))
    ax.set_title(f"{title}  (RMSE {rmse:.2f} °C)")
    ax.set_xlabel("time (UTC)")
    ax.set_ylabel("temperature (°C)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.legend(loc="best", fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


def plot_validation(ds: Dataset, t_est: np.ndarray, matured: np.ndarray, path: Path, title: str) -> None:
    """Measured vs KF estimate vs matured 30-min forecast."""
    t = _times(ds)
    fig, ax = plt.subplots(figsize=(10, 4.5))
    ax.plot(t, ds.temp, ".", ms=2, color="0.6", label="measured")
    ax.plot(t, t_est, "-", lw=1.2, color="tab:blue", label="twin estimate (Kalman)")
    m = ~np.isnan(matured)
    ax.plot(np.array(t)[m], matured[m], "-", lw=1.2, color="tab:orange", label="forecast made 30 min earlier")
    err = matured[m] - ds.temp[m]
    ax.set_title(f"{title}  (30-min forecast RMSE {np.sqrt(np.mean(err**2)):.2f} °C)")
    ax.set_xlabel("time (UTC)")
    ax.set_ylabel("temperature (°C)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%H:%M"))
    ax.legend(loc="best", fontsize=8)
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


def plot_rmse_vs_horizon(rows: list[dict], path: Path) -> None:
    """RMSE of matured forecasts vs horizon, one line per dataset."""
    fig, ax = plt.subplots(figsize=(6, 4))
    for row in rows:
        keys = [k for k in row if k.startswith("rmse_h_")]
        mins = [int(k.removeprefix("rmse_h_").removesuffix("min")) for k in keys]
        ax.plot(mins, [row[k] for k in keys], "o-", label=row["dataset"])
    ax.axhline(1.0, color="tab:red", ls="--", lw=1, label="target at 30 min")
    ax.set_xlabel("forecast horizon (min)")
    ax.set_ylabel("RMSE (°C)")
    ax.set_title("Forecast error vs horizon")
    ax.grid(alpha=0.3)
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(path, dpi=DPI)
    plt.close(fig)


def plot_residual_hist(datasets: list[Dataset], p: ModelParams, path: Path) -> None:
    """Histogram of open-loop residuals over the training data."""
    res = np.concatenate([simulate_fast(_theta(p), ds) - ds.temp for ds in datasets])
    fig, ax = plt.subplots(figsize=(6, 4))
    ax.hist(res, bins=60, color="tab:blue", alpha=0.8)
    ax.set_xlabel("simulated − measured (°C)")
    ax.set_ylabel("count")
    ax.set_title(f"Training residuals (mean {res.mean():+.2f}, std {res.std():.2f} °C)")
    ax.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(path, dpi=DPI)
    plt.close(fig)
