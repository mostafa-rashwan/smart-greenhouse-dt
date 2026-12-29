"""`ghdt-experiments control|whatif|e6|seeds|all`: the quantitative results chapter (T11).

Why: produces every experiment figure and table of the report from one command, in batch mode
(in-process loop, no broker), in a few minutes:
  control -> report/figures/exp_control_temps.png, exp_kpis.png, exp_soil_pump.png, report/tables/exp_kpis.md
  whatif  -> report/figures/exp_whatif_W1.png, W2, W3 and report/tables/exp_whatif.md
  e6      -> data/validation/E6.csv (twin mode, seed 306) evaluated with ghdt.calib.evaluate
             -> report/tables/exp_e6.md
  seeds   -> ten unseen days in rule and twin mode, spread over the CPU cores -> report/tables/exp_seeds.md
Raw runs are saved under data/experiments/ (CSV) for later plotting. `--hours` shortens the control runs and
`--out DIR` redirects every output (the release check uses both so the report's results stay untouched).
"""

from __future__ import annotations

import argparse
import logging
import math
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402

from ghdt.experiments import kpis, scenarios  # noqa: E402
from ghdt.experiments.closed_loop import run  # noqa: E402

log = logging.getLogger("ghdt.experiments")
ROOT = Path(__file__).resolve().parents[3]
FIG = ROOT / "report" / "figures"
TAB = ROOT / "report" / "tables"
DATA = ROOT / "data" / "experiments"
DPI = 150


def _save(fig: plt.Figure, name: str) -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    fig.tight_layout()
    fig.savefig(FIG / name, dpi=DPI)
    plt.close(fig)


def _fmt_time(ax: plt.Axes, fmt: str = "%d %H:%M") -> None:
    ax.xaxis.set_major_formatter(mdates.DateFormatter(fmt))
    ax.grid(alpha=0.3)


# --------------------------------------------------------------------------- control comparison
def cmd_control(hours: float = scenarios.CONTROL_HOURS) -> list[dict]:
    """X1 to X3: `hours` each (48 for the report), same weather."""
    runs = {}
    for key, (mode, label) in scenarios.CONTROL.items():
        t0 = time.time()
        df = run(mode, scenarios.SEED, hours, start=scenarios.START)
        log.info("%s (%s) done in %.1f s", key, label, time.time() - t0)
        DATA.mkdir(parents=True, exist_ok=True)
        df.drop(columns=["time"]).to_csv(DATA / f"{key}.csv", index=False)
        runs[key] = df
    rows = [kpis.compute(df, f"{k} {scenarios.CONTROL[k][1]}") for k, df in runs.items()]
    TAB.mkdir(parents=True, exist_ok=True)
    note = (
        f"Seed {scenarios.SEED}, {hours:g} h from {scenarios.START}, comfort band "
        f"[{kpis.BAND[0]:g}, {kpis.BAND[1]:g}] °C on the true air temperature. X1 = edge in manual with "
        "no commands (edge safety still active)."
    )
    (TAB / "exp_kpis.md").write_text(
        kpis.to_markdown(rows, "Control comparison KPIs", note), encoding="utf-8"
    )
    _plot_control(runs)
    _plot_kpis(rows)
    _plot_soil(runs)
    return rows


def _plot_control(runs: dict[str, pd.DataFrame]) -> None:
    fig, axes = plt.subplots(len(runs), 1, figsize=(11, 8.5), sharex=True)
    for ax, (key, df) in zip(axes, runs.items(), strict=True):
        ax.axhspan(*kpis.BAND, color="tab:green", alpha=0.08, label="comfort band")
        ax.plot(df["time"], df["T_a"], color="tab:red", lw=1.1, label="air T (true)")
        ax.plot(df["time"], df["t_out"], color="tab:green", lw=0.8, ls="--", label="outdoor T")
        ax.set_ylabel("°C")
        ax2 = ax.twinx()
        ax2.step(df["time"], df["act_fan"] * 0.9, where="post", color="tab:cyan", lw=0.8, label="fan")
        ax2.step(df["time"], df["act_heater"] * 0.8, where="post", color="tab:orange", lw=0.8, label="heater")
        ax2.set_ylim(-0.05, 4)
        ax2.set_yticks([])
        ax.set_title(f"{key}: {scenarios.CONTROL[key][1]}", fontsize=10, loc="left")
        _fmt_time(ax)
        if key == "X1":
            h1, l1 = ax.get_legend_handles_labels()
            h2, l2 = ax2.get_legend_handles_labels()
            ax.legend(h1 + h2, l1 + l2, fontsize=7, loc="upper left", ncol=5)
    axes[-1].set_xlabel("time (UTC, day hh:mm)")
    _save(fig, "exp_control_temps.png")


def _plot_kpis(rows: list[dict]) -> None:
    metrics = [
        ("deg_min_out", "degree-min outside band"),
        ("switches_fan_heater", "fan+heater switches"),
        ("heater_on_h", "heater ON (h)"),
        ("fan_on_h", "fan ON (h)"),
        ("soil_below35_h", "soil < 35 % (h)"),
    ]
    fig, axes = plt.subplots(1, len(metrics), figsize=(13, 3.4))
    names = [r["run"].split()[0] for r in rows]
    colors = ["0.6", "tab:blue", "tab:green"]
    for ax, (k, label) in zip(axes, metrics, strict=True):
        vals = [r[k] for r in rows]
        ax.bar(names, vals, color=colors[: len(rows)])
        for i, v in enumerate(vals):
            ax.text(i, v, f"{v:.0f}" if v >= 10 else f"{v:.1f}", ha="center", va="bottom", fontsize=8)
        ax.set_title(label, fontsize=9)
        ax.grid(axis="y", alpha=0.3)
    fig.suptitle("X1 no control, X2 rule, X3 twin (48 h, same weather)", fontsize=10)
    _save(fig, "exp_kpis.png")


def _plot_soil(runs: dict[str, pd.DataFrame]) -> None:
    fig, axes = plt.subplots(2, 1, figsize=(11, 5.5), sharex=True)
    for ax, key in zip(axes, ("X2", "X3"), strict=True):
        df = runs[key]
        ax.plot(df["time"], df["soil_true"], color="tab:brown", lw=1, label="soil moisture (true)")
        ax.axhline(35, color="tab:red", ls="--", lw=0.8, label="35 % (pump on)")
        ax2 = ax.twinx()
        ax2.step(df["time"], df["act_pump"], where="post", color="tab:blue", lw=0.6, label="pump")
        ax2.set_ylim(-0.05, 3)
        ax2.set_yticks([])
        ax.set_ylabel("%")
        p = kpis.pulses(df["act_pump"])
        on = (df["act_pump"] > 0).sum() * 5 / 60
        ax.set_title(
            f"{key} {scenarios.CONTROL[key][1]}: {p} pump starts, {on:.0f} min ON", fontsize=10, loc="left"
        )
        _fmt_time(ax)
        h1, l1 = ax.get_legend_handles_labels()
        h2, l2 = ax2.get_legend_handles_labels()
        ax.legend(h1 + h2, l1 + l2, fontsize=7, loc="lower left")
    axes[-1].set_xlabel("time (UTC)")
    _save(fig, "exp_soil_pump.png")


# --------------------------------------------------------------------------- what-if
def cmd_whatif() -> list[dict]:
    """W1, W2 (one rule-mode day) and W3 (fan failure, twin mode)."""
    w = scenarios.W12
    df = run(w["mode"], scenarios.SEED, w["hours"], start=w["start"], events=scenarios.whatif_events())
    DATA.mkdir(parents=True, exist_ok=True)
    df.drop(columns=["time"]).to_csv(DATA / "W12.csv", index=False)
    rows = [_plot_whatif(df, name) for name in ("W1", "W2")]
    w3 = run(
        scenarios.W3["mode"],
        scenarios.SEED,
        scenarios.W3["hours"],
        start=scenarios.W3["start"],
        events=scenarios.fan_failure_events(),
    )
    w3.drop(columns=["time"]).to_csv(DATA / "W3.csv", index=False)
    rows.append(_plot_w3(w3))
    note = (
        "W1/W2: the twin's what-if answer (held actuators, from its estimate at that moment) vs the measured "
        "temperature while the actuators were really forced. W3: fan failure at 12:00 in twin mode."
    )
    (TAB / "exp_whatif.md").write_text(kpis.to_markdown(rows, "What-if scenarios", note), encoding="utf-8")
    return rows


def _plot_whatif(df: pd.DataFrame, name: str) -> dict:
    res = df.attrs["notes"][name]["res"]
    traj = np.array(res["traj"], dtype=float)
    base = np.array(res["baseline_traj"], dtype=float)
    t0, t1 = traj[0, 0], traj[-1, 0]
    seg = df[(df["ts"] >= t0 - 15 * 60_000) & (df["ts"] <= t1 + 15 * 60_000)]
    inside = df[(df["ts"] >= t0) & (df["ts"] <= t1)]
    pred = np.interp(inside["ts"], traj[:, 0], traj[:, 1])
    err = pred - inside["temp"].to_numpy(dtype=float)
    end_meas = float(inside["temp"].dropna().iloc[-1])
    to_dt = lambda a: pd.to_datetime(a, unit="ms", utc=True)  # noqa: E731
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.plot(seg["time"], seg["temp"], ".", ms=3, color="0.4", label="measured")
    ax.plot(to_dt(traj[:, 0]), traj[:, 1], "-", lw=2, color="tab:blue", label="twin what-if (forced)")
    ax.plot(
        to_dt(base[:, 0]), base[:, 1], "--", lw=1.5, color="tab:orange", label="twin baseline (no change)"
    )
    ax.axvspan(to_dt(t0), to_dt(t1), color="tab:blue", alpha=0.07, label="actuator forced")
    what = "fan ON" if name == "W1" else "heater ON"
    ax.set_title(
        f"{name}: {what} for 30 min (end: predicted {traj[-1, 1]:.2f}, measured {end_meas:.2f} °C)",
        fontsize=10,
    )
    ax.set_ylabel("temperature (°C)")
    ax.set_xlabel("time (UTC)")
    _fmt_time(ax, "%H:%M")
    ax.legend(fontsize=8)
    _save(fig, f"exp_whatif_{name}.png")
    return {
        "scenario": f"{name} {what} 30 min",
        "start_utc": to_dt(t0).strftime("%H:%M"),
        "pred_end_C": float(traj[-1, 1]),
        "baseline_end_C": float(base[-1, 1]),
        "meas_end_C": end_meas,
        "end_error_C": float(traj[-1, 1] - end_meas),
        "rmse_path_C": float(np.sqrt(np.nanmean(err**2))),
        "alarms": "-",
    }


def _plot_w3(df: pd.DataFrame) -> dict:
    fail_ts = df.attrs["notes"]["W3"]["ts"]
    before = df[(df["ts"] < fail_ts) & (df["ts"] >= fail_ts - 2 * 3600_000)]
    after = df[df["ts"] >= fail_ts + 1800_000]

    def r30(d: pd.DataFrame) -> float:
        e = (d["t_pred_h_for_now"] - d["temp"]).dropna()
        return float(np.sqrt((e**2).mean())) if len(e) else math.nan

    al = [a for a in df.attrs["alarms"] if a["ts"] >= fail_ts]
    codes = sorted({a["code"] for a in al})
    fig, (ax, axr) = plt.subplots(2, 1, figsize=(10, 6), sharex=True, gridspec_kw={"height_ratios": [2, 1]})
    ax.plot(df["time"], df["T_a"], color="tab:red", lw=1, label="air T (true)")
    ax.plot(df["time"], df["t_est"], color="tab:blue", lw=1, label="twin estimate")
    ax.plot(
        df["time"],
        df["t_pred_h_for_now"],
        color="tab:orange",
        lw=1,
        ls="--",
        label="forecast made 30 min earlier",
    )
    ax.step(
        df["time"],
        df["act_fan"] * 2 + 15,
        where="post",
        color="tab:cyan",
        lw=0.8,
        label="fan commanded (offset)",
    )
    fail = pd.to_datetime(fail_ts, unit="ms", utc=True)
    for a in al:
        if a["code"] in ("FORECAST_OVERHEAT", "OVERHEAT"):
            ax.axvline(pd.to_datetime(a["ts"], unit="ms", utc=True), color="tab:red", lw=0.6, alpha=0.5)
    ax.axvline(fail, color="k", ls=":", lw=1.2, label="fan fails (12:00)")
    ax.set_ylabel("°C")
    ax.legend(fontsize=7, loc="upper left", ncol=2)
    ax.set_title(
        f"W3 fan failure in twin mode; alarms after failure: {', '.join(codes) or 'none'}", fontsize=10
    )
    axr.plot(df["time"], df["rmse_h"], color="tab:purple", lw=1.2)
    axr.axhline(1.0, color="tab:red", ls="--", lw=0.8)
    axr.axvline(fail, color="k", ls=":", lw=1.2)
    axr.set_ylabel("live rmse_h (°C)")
    axr.set_xlabel("time (UTC)")
    _fmt_time(ax, "%H:%M")
    _fmt_time(axr, "%H:%M")
    _save(fig, "exp_whatif_W3.png")
    return {
        "scenario": "W3 fan failure at 12:00 (twin mode)",
        "start_utc": "12:00",
        "pred_end_C": math.nan,
        "baseline_end_C": math.nan,
        "meas_end_C": float(df["T_a"].max()),
        "end_error_C": r30(after) - r30(before),
        "rmse_path_C": r30(after),
        "alarms": " ".join(f"{c}x{sum(a['code'] == c for a in al)}" for c in codes) or "-",
    }


# --------------------------------------------------------------------------- E6
def cmd_e6() -> list[dict]:
    """Final validation: E6 twin-mode day (seed 306) evaluated like E5."""
    from ghdt.calib import experiments as cexp
    from ghdt.calib.evaluate import evaluate
    from ghdt.twin.engine import TwinEngine
    from ghdt.twin.model import PARAMS_PATH, ModelParams, load_config

    path = cexp.generate_twin_mode_e6(lambda: TwinEngine(PARAMS_PATH, validate_out=False))
    cfg = load_config()
    rows = evaluate([path], ModelParams(**cfg["params"]), cfg["kf"]["q"], cfg["kf"]["r"])
    keep = [
        "dataset",
        "samples",
        "rmse_1step",
        "rmse_30min_live",
        "rmse_h_30min",
        "rmse_30min_no_switch",
        "rmse_30min_switch",
        "rmse_30min_known_inputs",
        "bias_30min",
        "max_err_30min",
    ]
    rows = [{k: r[k] for k in keep} for r in rows]
    note = (
        "E6: twin mode, seed 306, 24 h, calibrated params. `rmse_30min_live` = the running twin's forecast "
        "(follows its own controller inside the horizon); `rmse_h_30min` = actuators held (diagnostic)."
    )
    (TAB / "exp_e6.md").write_text(kpis.to_markdown(rows, "Final validation E6", note), encoding="utf-8")
    return rows


# --------------------------------------------------------------------------- unseen days
def _seed_day(job: tuple[str, int]) -> dict:
    mode, seed = job
    df = run(mode, seed, scenarios.TEST_HOURS, start=scenarios.TEST_START)
    return {"mode": mode, **kpis.compute(df, str(seed))}


def cmd_seeds() -> list[dict]:
    """Rule and twin mode on the same ten unseen days: mean and range of the main KPIs."""
    jobs = [(mode, seed) for mode in ("rule", "twin") for seed in scenarios.TEST_SEEDS]
    with ProcessPoolExecutor() as pool:
        days = pd.DataFrame(pool.map(_seed_day, jobs))
    columns = {
        "rmse_30min_twin": "30-min forecast RMSE, twin (°C)",
        "rmse_30min_persistence": "30-min forecast RMSE, persistence (°C)",
        "deg_min_out": "degree-minutes outside [18, 30] °C",
        "switches_fan_heater": "fan + heater switches",
        "heater_on_h": "heater on (h)",
        "fan_on_h": "fan on (h)",
    }
    rows = []
    for key, label in columns.items():
        row = {"metric (mean, min to max)": label}
        for mode, d in days.groupby("mode"):
            row[f"{mode} mode"] = f"{d[key].mean():.2f} ({d[key].min():.2f} to {d[key].max():.2f})"
        rows.append(row)
    seeds = scenarios.TEST_SEEDS
    note = (
        f"Weather and sensor seeds {seeds[0]} to {seeds[-1]}, {scenarios.TEST_HOURS} h each from "
        f"{scenarios.TEST_START}, never used for fitting or tuning. Both modes see the same days. "
        "Persistence predicts that the temperature in 30 min equals the one measured now."
    )
    TAB.mkdir(parents=True, exist_ok=True)
    (TAB / "exp_seeds.md").write_text(kpis.to_markdown(rows, "Ten unseen days", note), encoding="utf-8")
    return rows


def main(argv: list[str] | None = None) -> None:
    """Entry point for the `ghdt-experiments` console script."""
    ap = argparse.ArgumentParser(prog="ghdt-experiments", description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["control", "whatif", "e6", "seeds", "all"])
    ap.add_argument("--hours", type=float, default=scenarios.CONTROL_HOURS, help="control run length (h)")
    ap.add_argument("--out", type=Path, default=None, help="output dir instead of report/")
    ap.add_argument("--log-level", default="INFO")
    a = ap.parse_args(argv)
    if a.out is not None:  # e.g. the release check: do not overwrite the report's results
        global FIG, TAB, DATA
        FIG, TAB, DATA = a.out / "figures", a.out / "tables", a.out / "data"
    logging.basicConfig(level=a.log_level.upper(), format="%(levelname)s %(name)s: %(message)s")
    t0 = time.time()
    if a.command in ("control", "all"):
        for r in cmd_control(a.hours):
            log.info("%s", r)
    if a.command in ("whatif", "all"):
        for r in cmd_whatif():
            log.info("%s", r)
    if a.command in ("e6", "all"):
        for r in cmd_e6():
            log.info("%s", r)
    if a.command in ("seeds", "all"):
        for r in cmd_seeds():
            log.info("%s", r)
    log.info("done in %.1f s", time.time() - t0)


if __name__ == "__main__":
    main()
