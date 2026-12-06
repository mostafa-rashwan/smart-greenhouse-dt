"""Load the truth-plant parameters from `truth_params.yaml` into frozen dataclasses.

Why: the "real" greenhouse must have fixed, documented constants. Frozen dataclasses make
accidental edits at runtime impossible, and `replace()` gives tests and scenarios a clean
way to change one knob (e.g. `soil_dry_multiplier`).
"""

from __future__ import annotations

from dataclasses import dataclass, fields
from pathlib import Path

import yaml

PARAMS_FILE = Path(__file__).with_name("truth_params.yaml")


@dataclass(frozen=True)
class PhysicsParams:
    """Thermal, humidity and soil constants of the truth plant (6.1 table)."""

    tau_env: float
    kappa_f: float
    tau_am: float
    tau_ma: float
    k_h: float
    tau_h: float
    g_s: float
    g_ms: float
    g_g: float
    e_s: float
    q_p: float
    e_t: float
    d_r: float
    tau_soil: float
    soil_dry_multiplier: float


@dataclass(frozen=True)
class WeatherParams:
    """Outdoor weather generator constants."""

    t_mean: float
    t_amp: float
    t_ou_sigma: float
    t_ou_tau: float
    s_peak: float
    kappa_mean: float
    kappa_sigma: float
    kappa_tau: float
    kappa_min: float
    kappa_max: float
    rh_mean: float
    rh_amp: float
    rh_min: float
    rh_max: float


@dataclass(frozen=True)
class SensorParams:
    """Sensor error models (DHT22, capacitive soil probe, BH1750)."""

    dht_in_t_bias: float
    dht_in_rh_bias: float
    dht_out_t_bias: float
    dht_out_rh_bias: float
    dht_t_noise: float
    dht_rh_noise: float
    dht_null_p: float
    soil_raw_dry: float
    soil_raw_slope: float
    soil_raw_noise: float
    lux_per_wm2: float
    lux_grow_full: float
    lux_rel_noise: float
    ts_jitter_ms: int


@dataclass(frozen=True)
class InitialState:
    """Initial plant state relative to the weather at t0."""

    t_above_out: float
    eta: float
    theta: float
    rh: float


@dataclass(frozen=True)
class TruthParams:
    """All truth-plant parameters."""

    physics: PhysicsParams
    weather: WeatherParams
    sensors: SensorParams
    initial: InitialState


def _build(cls: type, data: dict):  # noqa: ANN202
    names = {f.name for f in fields(cls)}
    missing = names - data.keys()
    if missing:
        raise ValueError(f"{cls.__name__}: missing {sorted(missing)}")
    return cls(**{k: data[k] for k in names})


def load_params(path: str | Path = PARAMS_FILE) -> TruthParams:
    """Read the YAML file and return validated, frozen parameters."""
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8"))
    return TruthParams(
        physics=_build(PhysicsParams, raw["physics"]),
        weather=_build(WeatherParams, raw["weather"]),
        sensors=_build(SensorParams, raw["sensors"]),
        initial=_build(InitialState, raw["initial"]),
    )
