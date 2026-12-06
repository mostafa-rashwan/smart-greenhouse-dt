"""`ghdt-calibrate`: generate datasets, fit the twin, evaluate it, write params.json and figures.

Subcommands: generate | fit | evaluate | all.
`params.json` keeps its `controller` section; only `params`, `kf` and `fit_info` are rewritten.
E6 (twin-mode closed loop) is generated and evaluated only when the twin engine (T07) is available.
"""

from __future__ import annotations

import argparse
import json
import logging
import time
from datetime import UTC, datetime
from pathlib import Path

from ghdt.calib import experiments, plots
from ghdt.calib.evaluate import evaluate, write_tables
from ghdt.calib.fit import fit_output_error, load_dataset, tune_q
from ghdt.twin.model import PARAMS_PATH, ModelParams, load_config

log = logging.getLogger("ghdt.calib")
ROOT = experiments.ROOT
FIG = ROOT / "report" / "figures"
TAB = ROOT / "report" / "tables"


def train_paths() -> list[Path]:
    """Training CSVs E1..E4."""
    return [experiments.CALIB_DIR / f"{n}.csv" for n in experiments.TRAIN]


def cmd_generate(include_e6: bool = False) -> None:
    """Write E1..E5 (and E6 if requested and possible)."""
    t0 = time.perf_counter()
    for p in experiments.generate(["E1", "E2", "E3", "E4", "E5"]):
        log.info("wrote %s", p.relative_to(ROOT))
    if include_e6:
        factory = _twin_factory()
        if factory is None:
            log.warning("E6 skipped: ghdt.twin.engine (T07) not available yet")
        else:
            log.info("wrote %s", experiments.generate_twin_mode_e6(factory).relative_to(ROOT))
    log.info("generate took %.1f s", time.perf_counter() - t0)


def _twin_factory():  # noqa: ANN202
    try:
        from ghdt.twin.engine import TwinEngine
    except ImportError:
        return None
    return lambda: TwinEngine(PARAMS_PATH)


def cmd_fit() -> dict:
    """Fit params on E1..E4, tune q on E4, write params.json; return the summary."""
    t0 = time.perf_counter()
    sets = [load_dataset(p) for p in train_paths()]
    res = fit_output_error(sets)
    cfg = load_config()
    r = float(cfg["kf"].get("r", 0.09))
    e4 = next(ds for ds in sets if ds.name == "E4")
    q, scores = tune_q(e4, res.params, r)
    cfg["params"] = {k: float(f"{v:.6g}") for k, v in res.params.as_dict().items()}
    cfg["kf"] = {"q": q, "r": r}
    cfg["fit_info"] = {
        "date": datetime.now(UTC).isoformat(timespec="seconds"),
        "method": "equation-error init + multi-start soft-L1 output-error (scipy least_squares)",
        "train": {ds.name: ds.sha for ds in sets},
        "se": {k: float(f"{v:.3g}") for k, v in res.se.items()},
        "train_rmse_open_loop": {k: round(v, 4) for k, v in res.rmse.items()},
        "q_grid_rmse_h": {f"{k:.0e}": round(v, 4) for k, v in scores.items()},
        "init": {k: float(f"{v:.4g}") for k, v in res.init.as_dict().items()},
    }
    PARAMS_PATH.write_text(json.dumps(cfg, indent=2) + "\n", encoding="utf-8")
    log.info(
        "fitted %s (se %s), q=%.0e, %.1f s", cfg["params"], cfg["fit_info"]["se"], q, time.perf_counter() - t0
    )
    rows = [
        {"param": k, "value": cfg["params"][k], "std_error": cfg["fit_info"]["se"][k]} for k in cfg["params"]
    ]
    TAB.mkdir(parents=True, exist_ok=True)
    lines = ["# Fitted twin parameters", "", "| param | value | std. error |", "|---|---|---|"]
    lines += [f"| {r_['param']} | {r_['value']:.6g} | {r_['std_error']:.3g} |" for r_ in rows]
    lines += [
        "",
        f"KF: q = {q:.0e} °C²/s (tuned on E4), r = {r} °C²",
        "",
        "Open-loop training RMSE: " + ", ".join(f"{k} {v:.3f} °C" for k, v in res.rmse.items()),
    ]
    (TAB / "calib_params.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    FIG.mkdir(parents=True, exist_ok=True)
    by = {ds.name: ds for ds in sets}
    plots.plot_fit(by["E2"], res.params, FIG / "calib_fit_E2.png", "E2 heater steps")
    plots.plot_fit(by["E3"], res.params, FIG / "calib_fit_E3.png", "E3 fan steps")
    plots.plot_residual_hist(sets, res.params, FIG / "calib_residual_hist.png")
    return cfg


def cmd_evaluate(clear_sky: bool | None = None) -> list[dict]:
    """Evaluate on E5 (and E6 if present); write metrics tables and figures."""
    cfg = load_config()
    p = ModelParams(**cfg["params"])
    q, r = float(cfg["kf"]["q"]), float(cfg["kf"]["r"])
    if clear_sky is None:
        clear_sky = bool(cfg.get("forecast", {}).get("clear_sky", False))
    paths = [experiments.VALID_DIR / "E5.csv"]
    e6 = experiments.VALID_DIR / "E6.csv"
    if e6.is_file():
        paths.append(e6)
    else:
        log.warning("E6 not evaluated (no data/validation/E6.csv; needs T07)")
    keep: dict = {}
    rows = evaluate(paths, p, q, r, clear_sky=clear_sky, keep=keep)
    note = f"Params from params.json; KF q={q:.0e}, r={r}; clear-sky lux shaping: {clear_sky}."
    write_tables(rows, TAB / "calib_metrics.md", TAB / "calib_metrics.csv", note)
    ds5, _out, lv = keep["E5"]
    plots.plot_validation(
        ds5,
        lv["t_est"],
        lv["matured_30"],
        FIG / "calib_validation_E5.png",
        "E5 validation (rule mode, unseen weather)",
    )
    plots.plot_rmse_vs_horizon(rows, FIG / "calib_rmse_vs_horizon.png")
    for row in rows:
        log.info(
            "%s: rmse_1step %.3f, live rmse_h(30 min) %.3f (held actuators %.3f), open-loop %.3f",
            row["dataset"],
            row["rmse_1step"],
            row["rmse_30min_live"],
            row["rmse_h_30min"],
            row["rmse_sim"],
        )
    return rows


def main(argv: list[str] | None = None) -> None:
    """Entry point for the `ghdt-calibrate` console script."""
    ap = argparse.ArgumentParser(prog="ghdt-calibrate", description=__doc__.splitlines()[0])
    ap.add_argument("command", choices=["generate", "fit", "evaluate", "all"])
    ap.add_argument("--log-level", default="INFO")
    args = ap.parse_args(argv)
    logging.basicConfig(level=args.log_level.upper(), format="%(levelname)s %(name)s: %(message)s")
    t0 = time.perf_counter()
    if args.command in ("generate", "all"):
        cmd_generate()
    if args.command in ("fit", "all"):
        cmd_fit()
    if args.command == "all":
        cmd_generate_e6_if_possible()
    if args.command in ("evaluate", "all"):
        cmd_evaluate()
    log.info("done in %.1f s", time.perf_counter() - t0)


def cmd_generate_e6_if_possible() -> None:
    """E6 uses the calibrated params, so it runs after `fit`."""
    factory = _twin_factory()
    if factory is None:
        log.warning("E6 skipped: ghdt.twin.engine (T07) not available yet")
        return
    log.info("wrote %s", experiments.generate_twin_mode_e6(factory).relative_to(ROOT))


if __name__ == "__main__":
    main()
