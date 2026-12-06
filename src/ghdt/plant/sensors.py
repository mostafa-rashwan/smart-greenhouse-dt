"""Sensor error models: turn the true plant state into what an ESP32 would actually read.

Why: real sensors have bias, noise, finite resolution, occasional failed reads and timing
jitter. Adding these makes the twin's job (Kalman filter, calibration) honest, and lets the
edge's safety logic (3 failed reads) be exercised.
  - DHT22 (indoor and outdoor): T and RH with bias + Gaussian noise, 0.1 resolution, rare nulls.
  - Capacitive soil probe: 12-bit ADC count, 3000 = dry, falls 18 counts per % moisture.
  - BH1750 light sensor: lux from sunlight (96 lux per W/m2) plus the grow light.
"""

from __future__ import annotations

import numpy as np

from ghdt.common.interfaces import SensorReadings
from ghdt.plant.params import SensorParams


class SensorModel:
    """Seeded sensor noise generator."""

    def __init__(self, seed: int, p: SensorParams) -> None:
        self.p = p
        self._rng = np.random.default_rng([int(seed), 202])

    def _dht(self, t: float, rh: float, t_bias: float, rh_bias: float) -> tuple[float | None, float | None]:
        """One DHT22 read: (temp, hum), both None on a failed read."""
        if self._rng.random() < self.p.dht_null_p:
            return None, None
        temp = t + t_bias + self._rng.normal(0.0, self.p.dht_t_noise)
        hum = rh + rh_bias + self._rng.normal(0.0, self.p.dht_rh_noise)
        hum = min(100.0, max(0.0, hum))
        return round(float(temp), 1), round(float(hum), 1)

    def read(
        self,
        ts_ms: int,
        t_a: float,
        rh: float,
        theta_s: float,
        s: float,
        grow: float,
        t_out: float,
        rh_out: float,
    ) -> SensorReadings:
        """Sample every sensor once from the true values at time `ts_ms`."""
        p = self.p
        temp, hum = self._dht(t_a, rh, p.dht_in_t_bias, p.dht_in_rh_bias)
        t_o, h_o = self._dht(t_out, rh_out, p.dht_out_t_bias, p.dht_out_rh_bias)
        raw = round(p.soil_raw_dry - p.soil_raw_slope * theta_s + self._rng.normal(0.0, p.soil_raw_noise))
        raw = int(min(4095, max(0, raw)))
        lux = p.lux_per_wm2 * s + p.lux_grow_full * grow / 100.0
        lux *= 1.0 + self._rng.normal(0.0, p.lux_rel_noise)
        lux = int(min(65535, max(0, round(lux))))
        jitter = int(self._rng.integers(-p.ts_jitter_ms, p.ts_jitter_ms + 1))
        return SensorReadings(
            ts=int(ts_ms) + jitter, temp=temp, hum=hum, soil_raw=raw, lux=lux, t_out=t_o, h_out=h_o
        )
