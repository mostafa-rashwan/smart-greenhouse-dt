"""30-minute forecast of the air temperature (section 6.4).

Why: the predictive controller and the dashboard need to know where the temperature is heading.
Over the horizon we don't know the future weather, so we assume:
  - outdoor temperature = last value + the linear trend of the last 15 min (slope clipped ±2 °C/h);
  - light = the mean of the last 5 min (persistence), optionally reshaped by the sun's path
    (the sun's position depends only on the clock, which the twin legitimately knows).
Then the model is stepped exactly (ZOH) every 60 s: 31 points from now to now + 30 min.

`forecast_policy` is the same, but lets a control policy change the actuators inside the horizon (the edge's
rule hysteresis, or a copy of the twin's own controller). Holding the actuators for 30 min is wrong whenever
a controller is active, and this was the main 30-min forecast error (T11).
"""

from __future__ import annotations

import math
from collections import deque
from collections.abc import Callable

from ghdt.twin.model import ModelParams, step_zoh

TREND_WINDOW_MS = 15 * 60_000
LUX_WINDOW_MS = 5 * 60_000
MAX_SLOPE_PER_S = 2.0 / 3600.0
# Light the grow lamp adds at 100 % duty, as seen by the BH1750 (device spec, section 6.1 sensor table).
GROW_LUX_FULL = 8000.0


def sun_shape(ts_ms: int) -> float:
    """Relative clear-sky sun intensity (0..1) at the UTC clock time; 06:00 to 20:00, peak 13:00."""
    h = (ts_ms / 3_600_000) % 24.0
    if 6.0 <= h <= 20.0:
        return max(0.0, math.sin(math.pi * (h - 6.0) / 14.0))
    return 0.0


class ExogenousEstimator:
    """Keeps a short history of outdoor temperature and light, and extrapolates them."""

    def __init__(self, clear_sky: bool = False) -> None:
        self.clear_sky = clear_sky
        self._t_out: deque[tuple[int, float]] = deque()
        self._lux: deque[tuple[int, float]] = deque()
        self.last_ts: int | None = None
        self._cache: dict[str, float] = {}  # slope / lux mean, recomputed only after an update

    def update(self, ts_ms: int, t_out: float | None, lux: float | None) -> None:
        """Add one telemetry sample (None values are skipped)."""
        self.last_ts = int(ts_ms)
        self._cache.clear()
        if t_out is not None:
            self._t_out.append((int(ts_ms), float(t_out)))
        if lux is not None:
            self._lux.append((int(ts_ms), float(lux)))
        while self._t_out and self._t_out[0][0] < ts_ms - TREND_WINDOW_MS:
            self._t_out.popleft()
        while self._lux and self._lux[0][0] < ts_ms - LUX_WINDOW_MS:
            self._lux.popleft()

    @property
    def ready(self) -> bool:
        """True once at least one outdoor temperature is known."""
        return bool(self._t_out)

    def slope(self) -> float:
        """Least-squares T_out trend in °C/s over the window, clipped to ±2 °C/h."""
        if "slope" not in self._cache:
            self._cache["slope"] = self._slope()
        return self._cache["slope"]

    def _slope(self) -> float:
        if len(self._t_out) < 2:
            return 0.0
        n = len(self._t_out)
        ts = [t / 1000.0 for t, _ in self._t_out]
        vs = [v for _, v in self._t_out]
        mt, mv = sum(ts) / n, sum(vs) / n
        den = sum((t - mt) ** 2 for t in ts)
        if den == 0:
            return 0.0
        s = sum((t - mt) * (v - mv) for t, v in zip(ts, vs, strict=True)) / den
        return max(-MAX_SLOPE_PER_S, min(MAX_SLOPE_PER_S, s))

    def t_out_at(self, ts_ms: int) -> float:
        """Assumed outdoor temperature at a future time."""
        if not self._t_out:
            raise ValueError("no outdoor temperature yet")
        t_last, v_last = self._t_out[-1]
        return v_last + self.slope() * (ts_ms - t_last) / 1000.0

    def lux_mean(self) -> float:
        """Mean light over the last 5 min (0 if unknown)."""
        if "lux" not in self._cache:
            self._cache["lux"] = sum(v for _, v in self._lux) / len(self._lux) if self._lux else 0.0
        return self._cache["lux"]

    def lux_at(self, ts_ms: int) -> float:
        """Assumed light at a future time (persistence, or sun-path scaling when enabled)."""
        mean = self.lux_mean()
        if not self.clear_sky or self.last_ts is None:
            return mean
        now_shape = sun_shape(self.last_ts)
        if now_shape < 0.05:
            return mean
        return mean * sun_shape(ts_ms) / now_shape


def forecast(
    t0: float,
    start_ms: int,
    act: dict,
    est: ExogenousEstimator,
    p: ModelParams,
    h_s: int = 1800,
    step_s: int = 60,
    lux_offset: float = 0.0,
) -> list[list[float]]:
    """Forecast `[[ts_ms, T], ...]` from `start_ms` to `start_ms + h_s` (h_s/step_s + 1 points).

    `act` holds the actuators assumed constant over the horizon (`fan`, `heater`; missing = 0).
    `lux_offset` is added to the assumed light (e.g. minus the grow light for an "all off" forecast).
    """
    u_fan = float(act.get("fan", 0))
    u_heater = float(act.get("heater", 0))
    traj = [[int(start_ms), float(t0)]]
    t = float(t0)
    for k in range(1, h_s // step_s + 1):
        ts_mid = start_ms + int((k - 0.5) * step_s * 1000)
        lux = max(0.0, est.lux_at(ts_mid) + lux_offset)
        t = step_zoh(t, step_s, u_fan, u_heater, est.t_out_at(ts_mid), lux, p)
        traj.append([int(start_ms + k * step_s * 1000), t])
    return traj


Policy = Callable[[float, dict, int], dict]  # (predicted T, current actuators, ts_ms) -> actuators


def forecast_policy(
    t0: float,
    start_ms: int,
    act: dict,
    est: ExogenousEstimator,
    p: ModelParams,
    policy: Policy,
    h_s: int = 1800,
    step_s: int = 60,
    grow_lux_full: float = GROW_LUX_FULL,
) -> list[list[float]]:
    """Like `forecast`, but `policy` may switch fan/heater/grow at the start of every step.

    The assumed light is the natural light (measured minus the current grow lamp) plus the lamp the policy
    chooses, so a policy that switches the grow light also changes the forecast light.
    """
    cur = {k: int(act.get(k, 0)) for k in ("fan", "heater", "pump", "grow")}
    lamp_now = grow_lux_full * cur["grow"] / 100.0
    traj = [[int(start_ms), float(t0)]]
    t = float(t0)
    for k in range(1, h_s // step_s + 1):
        ts_mid = start_ms + int((k - 0.5) * step_s * 1000)
        cur = policy(t, cur, ts_mid)
        lux = max(0.0, est.lux_at(ts_mid) - lamp_now) + grow_lux_full * cur.get("grow", 0) / 100.0
        t = step_zoh(t, step_s, float(cur["fan"]), float(cur["heater"]), est.t_out_at(ts_mid), lux, p)
        traj.append([int(start_ms + k * step_s * 1000), t])
    return traj


def rule_policy(cfg: dict) -> Policy:
    """The edge's rule-mode hysteresis for fan and heater (contract edge_logic.md), applied to predicted T."""

    def pol(t: float, a: dict, _ts: int) -> dict:
        a = dict(a)
        if t > cfg["fan_on"]:
            a["fan"] = 1
        elif t < cfg["fan_off"]:
            a["fan"] = 0
        if t < cfg["heater_on"]:
            a["heater"] = 1
        elif t > cfg["heater_off"]:
            a["heater"] = 0
        if a["fan"] and a["heater"]:  # edge interlock
            a["heater"] = 0
        return a

    return pol
