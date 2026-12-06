"""Twin model: first-order lumped-capacitance air temperature (section 6.2).

    dT/dt = a(u_fan)·(T_out − T) + k_h·u_heater + g_l·L + b,   a(u_fan) = (1 + c_f·u_fan)/τ,   L = lux/1000

Why: the catalogue asks for a simple physics-based twin. One thermal node is enough to predict
30 minutes ahead once calibrated, and it has an exact solution when the inputs are held constant
over a step (zero-order hold), so irregular sample spacing needs no special handling:

    T_eq = T_out + (k_h·u_heater + g_l·L + b)/a,     T(t+Δ) = T_eq + (T(t) − T_eq)·exp(−a·Δ)

Parameters: τ envelope time constant (s), c_f fan ventilation multiplier, k_h heater heating rate
(°C/s), g_l light/solar gain (°C/s per klux), b unmodelled bias (°C/s).
"""

from __future__ import annotations

import json
import math
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np

PARAMS_PATH = Path(__file__).with_name("params.json")


@dataclass(frozen=True)
class ModelParams:
    """Twin parameters θ = {τ, c_f, k_h, g_l, b}."""

    tau: float = 600.0
    c_f: float = 2.0
    k_h: float = 0.01
    g_l: float = 1e-4
    b: float = 0.0

    def as_dict(self) -> dict[str, float]:
        """Plain dict (used in `twin/predict.params` and params.json)."""
        return asdict(self)


def exchange_rate(u_fan: float, p: ModelParams) -> float:
    """a(u_fan) = (1 + c_f·u_fan)/τ in 1/s: the fan multiplies the air exchange with outside."""
    return (1.0 + p.c_f * u_fan) / p.tau


def equilibrium(u_fan: float, u_heater: float, t_out: float, lux: float, p: ModelParams) -> float:
    """Temperature the greenhouse settles at if these inputs were held forever."""
    a = exchange_rate(u_fan, p)
    return t_out + (p.k_h * u_heater + p.g_l * lux / 1000.0 + p.b) / a


def step_zoh(
    t: float, dt: float, u_fan: float, u_heater: float, t_out: float, lux: float, p: ModelParams
) -> float:
    """Exact solution over `dt` seconds with inputs held constant (zero-order hold)."""
    a = exchange_rate(u_fan, p)
    t_eq = equilibrium(u_fan, u_heater, t_out, lux, p)
    return t_eq + (t - t_eq) * math.exp(-a * dt)


def simulate(
    t0: float, ts_ms: Sequence[int], inputs: Sequence[Sequence[float]], p: ModelParams
) -> np.ndarray:
    """Open-loop run of the model over sample times `ts_ms`.

    `inputs[i] = (u_fan, u_heater, t_out, lux)` is held from `ts_ms[i]` to `ts_ms[i+1]`.
    Returns the temperature at every sample time (`out[0] = t0`).
    """
    n = len(ts_ms)
    out = np.empty(n)
    if n == 0:
        return out
    out[0] = t0
    for i in range(n - 1):
        dt = (ts_ms[i + 1] - ts_ms[i]) / 1000.0
        u_fan, u_heater, t_out, lux = inputs[i]
        out[i + 1] = step_zoh(out[i], dt, u_fan, u_heater, t_out, lux, p)
    return out


def load_config(path: str | Path = PARAMS_PATH) -> dict:
    """Read the whole twin config (`params`, `kf`, `controller`, `horizon_s`, ...)."""
    return json.loads(Path(path).read_text(encoding="utf-8"))


def load_params(path: str | Path = PARAMS_PATH) -> ModelParams:
    """Read only the model parameters from params.json."""
    return ModelParams(**load_config(path)["params"])
