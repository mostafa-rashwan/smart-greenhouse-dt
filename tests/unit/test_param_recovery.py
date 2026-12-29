"""Parameter recovery report: fitted twin vs effective values derived from the truth plant.

This is the ONLY place outside ghdt.plant allowed to read the truth parameters. Recovery is reported
(report/tables/param_recovery.md). The steady-state effects must match the plant; the time constant must not,
because the one-node twin also has to stand in for the slow thermal mass.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from ghdt.plant.params import load_params as load_truth
from ghdt.twin.model import load_config

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "report" / "tables" / "param_recovery.md"


def test_param_recovery_report() -> None:
    truth = load_truth().physics
    fit = load_config()["params"]
    rows = [
        ("envelope time constant τ (s)", truth.tau_env, fit["tau"],
         "truth: air-only τ_env; the twin also absorbs the slow thermal mass, so it fits longer"),
        ("fan exchange multiplier c_f", truth.kappa_f, fit["c_f"], "fan multiplies air exchange by 1 + c_f"),
        ("heater steady gain k_h·τ (°C)", truth.k_h * truth.tau_env, fit["k_h"] * fit["tau"],
         "temperature rise with heater ON, fan OFF, steady state"),
        ("fan-on steady heater gain (°C)", truth.k_h * truth.tau_env / (1 + truth.kappa_f),
         fit["k_h"] * fit["tau"] / (1 + fit["c_f"]), "same with fan ON"),
    ]
    lines = ["# Parameter recovery (fitted twin vs truth-derived)", "",
             "| quantity | truth-derived | fitted | ratio | note |", "|---|---|---|---|---|"]
    for name, t, f, note in rows:
        lines.append(f"| {name} | {t:.4g} | {f:.4g} | {f / t:.2f} | {note} |")
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert fit["c_f"] == pytest.approx(truth.kappa_f, rel=0.15)
    assert fit["k_h"] * fit["tau"] == pytest.approx(truth.k_h * truth.tau_env, rel=0.10)
    assert fit["tau"] > truth.tau_env
