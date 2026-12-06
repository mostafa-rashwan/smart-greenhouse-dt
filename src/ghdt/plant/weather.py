"""Seeded outdoor weather: temperature, humidity and solar irradiance over the day.

Why: the greenhouse is driven by the outside world. A daily sine gives the predictable
part; Ornstein-Uhlenbeck (OU) noise gives realistic slow random wander (temperature
drift, passing clouds) that the twin cannot know in advance. OU is advanced with its
exact discrete update, so the result does not depend on the step size.
"""

from __future__ import annotations

import math

import numpy as np

from ghdt.plant.params import WeatherParams

MS_PER_HOUR = 3_600_000


def hour_of_day(t_ms: int) -> float:
    """UTC hour of day (0..24) for an epoch-ms timestamp."""
    return (t_ms / MS_PER_HOUR) % 24.0


def clear_sky(h: float, s_peak: float) -> float:
    """Clear-sky irradiance W/m2: half sine from 06:00 to 20:00, peak at 13:00."""
    if 6.0 <= h <= 20.0:
        return s_peak * max(0.0, math.sin(math.pi * (h - 6.0) / 14.0))
    return 0.0


class Weather:
    """Outdoor conditions. Call `at(t_ms)` with non-decreasing times."""

    def __init__(
        self,
        seed: int,
        start_ms: int,
        p: WeatherParams,
        frozen: dict | None = None,
    ) -> None:
        self.p = p
        self.frozen = frozen
        self._rng = np.random.default_rng([int(seed), 101])
        self._buf: list[float] = []  # pre-drawn normals: one numpy call per 4096 draws (speed)
        self._t_ms = int(start_ms)
        # Start both OU processes from their stationary distribution.
        self._t_noise = float(self._rng.normal(0.0, p.t_ou_sigma))
        self._kappa_raw = float(self._rng.normal(p.kappa_mean, p.kappa_sigma))
        self.kappa = self._clip_kappa(self._kappa_raw)

    def _normal(self) -> float:
        if not self._buf:
            self._buf = self._rng.standard_normal(4096).tolist()[::-1]
        return self._buf.pop()

    def _clip_kappa(self, k: float) -> float:
        return min(self.p.kappa_max, max(self.p.kappa_min, k))

    def _ou(self, x: float, mean: float, sigma: float, tau: float, dt: float) -> float:
        """Exact OU step: x relaxes to `mean` with time constant `tau`, stationary std `sigma`."""
        a = math.exp(-dt / tau)
        return mean + (x - mean) * a + sigma * math.sqrt(1.0 - a * a) * self._normal()

    def at(self, t_ms: int) -> tuple[float, float, float]:
        """Return `(T_out degC, RH_out %, S W/m2)` at `t_ms` (must not go back in time)."""
        if self.frozen is not None:
            f = self.frozen
            return float(f["T_out"]), float(f["RH_out"]), float(f["S"])
        if t_ms < self._t_ms:
            raise ValueError(f"weather time went backwards: {t_ms} < {self._t_ms}")
        dt = (t_ms - self._t_ms) / 1000.0
        if dt > 0:
            p = self.p
            self._t_noise = self._ou(self._t_noise, 0.0, p.t_ou_sigma, p.t_ou_tau, dt)
            self._kappa_raw = self._ou(self._kappa_raw, p.kappa_mean, p.kappa_sigma, p.kappa_tau, dt)
            self.kappa = self._clip_kappa(self._kappa_raw)
            self._t_ms = int(t_ms)
        p = self.p
        h = hour_of_day(t_ms)
        day = math.sin(2.0 * math.pi * (h - 9.0) / 24.0)
        t_out = p.t_mean + p.t_amp * day + self._t_noise
        rh_out = min(p.rh_max, max(p.rh_min, p.rh_mean - p.rh_amp * day))
        s = self.kappa * clear_sky(h, p.s_peak)
        return t_out, rh_out, s
