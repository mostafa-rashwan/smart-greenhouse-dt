"""Control and twin KPIs (section 6.8) computed from a closed-loop DataFrame.

Why: one number per question an examiner asks. "How well did it keep the comfort band?" = degree-minutes
outside [18, 30] °C of the true air temperature; "at what cost?" = actuator switches and ON-hours, pump
water; "did the plants suffer?" = time with soil below 35 %; "how good was the twin?" = its live 30-min
forecast RMSE. Plain pandas, no plant or twin imports.
"""

from __future__ import annotations

import math

import pandas as pd

BAND = (18.0, 30.0)
SAMPLE_S = 5


def switches(s: pd.Series) -> int:
    """Number of value changes in an actuator column."""
    return int((s.diff().fillna(0) != 0).sum())


def pulses(s: pd.Series) -> int:
    """Number of OFF -> ON transitions."""
    on = s > 0
    return int((on & ~on.shift(fill_value=False)).sum())


def compute(df: pd.DataFrame, name: str) -> dict:
    """KPIs of one run."""
    dt_h = SAMPLE_S / 3600.0
    t = df["T_a"]
    out = (BAND[0] - t).clip(lower=0) + (t - BAND[1]).clip(lower=0)
    err = (
        (df["t_pred_h_for_now"] - df["temp"]).dropna() if "t_pred_h_for_now" in df else pd.Series(dtype=float)
    )
    return {
        "run": name,
        "deg_min_out": float(out.sum() * SAMPLE_S / 60.0),
        "T_max": float(t.max()),
        "T_min": float(t.min()),
        "switches_fan_heater": switches(df["act_fan"]) + switches(df["act_heater"]),
        "switches_all": sum(switches(df[f"act_{k}"]) for k in ("fan", "heater", "pump", "grow")),
        "heater_on_h": float((df["act_heater"] > 0).sum() * dt_h),
        "fan_on_h": float((df["act_fan"] > 0).sum() * dt_h),
        "pump_on_min": float((df["act_pump"] > 0).sum() * SAMPLE_S / 60.0),
        "pump_pulses": pulses(df["act_pump"]),
        "soil_below35_h": float((df["soil_true"] < 35.0).sum() * dt_h),
        "rmse_30min_twin": float(math.sqrt((err**2).mean())) if len(err) else math.nan,
    }


def to_markdown(rows: list[dict], title: str, note: str = "") -> str:
    """Markdown table (floats with 2 decimals)."""
    cols = list(rows[0].keys())

    def fmt(v: object) -> str:
        return f"{v:.2f}" if isinstance(v, float) else str(v)

    lines = [f"# {title}", ""]
    if note:
        lines += [note, ""]
    lines += ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    lines += ["| " + " | ".join(fmt(r[c]) for c in cols) + " |" for r in rows]
    return "\n".join(lines) + "\n"
