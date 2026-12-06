"""The virtual greenhouse ("truth plant"): weather + physics + sensors behind `PlantProtocol`.

Why: this object replaces the physical greenhouse. The edge only sees `read_sensors()`;
the true internal state is exposed only through `truth()` (published on `sim/truth` for
evaluation, never consumed by the twin). Everything is seeded, so a run is reproducible.

Scenario knobs (`overrides`):
  - soil_dry_multiplier: float  (scales evapotranspiration; demo uses 10)
  - fan_effective: bool         (False = fan commanded but has no effect; what-if W3)
  - weather_seed: int           (weather stream independent of the sensor seed)
  - weather_frozen: {T_out, S, RH_out}  (constant weather, for tests)
"""

from __future__ import annotations

import math
from dataclasses import replace

from ghdt.common.interfaces import Actuators, SensorReadings
from ghdt.plant import physics
from ghdt.plant.params import TruthParams, load_params
from ghdt.plant.sensors import SensorModel
from ghdt.plant.weather import Weather

SUBSTEP_S = 1.0
KNOWN_OVERRIDES = {"soil_dry_multiplier", "fan_effective", "weather_seed", "weather_frozen"}


class Plant:
    """Deterministic, seeded truth plant implementing `PlantProtocol`."""

    def __init__(
        self,
        seed: int,
        start_ms: int,
        params: TruthParams | None = None,
        overrides: dict | None = None,
    ) -> None:
        overrides = dict(overrides or {})
        unknown = set(overrides) - KNOWN_OVERRIDES
        if unknown:
            raise ValueError(f"unknown plant overrides: {sorted(unknown)}")
        params = params or load_params()
        if "soil_dry_multiplier" in overrides:
            params = replace(
                params,
                physics=replace(params.physics, soil_dry_multiplier=float(overrides["soil_dry_multiplier"])),
            )
        self.params = params
        self.fan_effective = bool(overrides.get("fan_effective", True))
        weather_seed = int(overrides.get("weather_seed", seed))
        self.weather = Weather(weather_seed, start_ms, params.weather, overrides.get("weather_frozen"))
        self.sensors = SensorModel(seed, params.sensors)
        self._t_ms = float(start_ms)
        self._act = Actuators()
        self._heater_s = 0.0

        self._w = self.weather.at(int(start_ms))
        t0 = self._w[0] + params.initial.t_above_out
        hum0 = params.initial.rh / 100.0 * physics.w_sat(t0)
        th = params.initial.theta
        self.x: physics.State = (t0, t0, params.initial.eta, hum0, th, th)

    @property
    def now_ms(self) -> int:
        """Current simulated time (epoch ms)."""
        return int(round(self._t_ms))

    def step(self, dt_s: float, act: Actuators) -> None:
        """Advance the plant by `dt_s` seconds with actuators `act`, in 1-s RK4 sub-steps."""
        self._act = Actuators(act.fan, act.heater, act.pump, act.grow)
        u = (
            float(act.fan if self.fan_effective else 0),
            float(1 if act.heater else 0),
            float(1 if act.pump else 0),
            float(min(100, max(0, act.grow))),
        )
        remaining = float(dt_s)
        while remaining > 1e-9:
            h = min(SUBSTEP_S, remaining)
            self.x = physics.rk4_step(self.x, u, self._w, self.params.physics, h)
            self._t_ms += h * 1000.0
            self._heater_s += h * u[1]
            remaining -= h
            self._w = self.weather.at(self.now_ms)

    def read_sensors(self) -> SensorReadings:
        """What the ESP32 reads right now (noisy, quantised, sometimes null)."""
        t_a, _t_m, _eta, hum, _theta, theta_s = self.x
        t_out, rh_out, s = self._w
        return self.sensors.read(
            self.now_ms, t_a, physics.rel_humidity(hum, t_a), theta_s, s, self._act.grow, t_out, rh_out
        )

    def truth(self) -> dict:
        """True state as the `sim/truth` payload (without `v`)."""
        t_a, t_m, _eta, hum, theta, _theta_s = self.x
        t_out, _rh_out, s = self._w
        return {
            "ts": self.now_ms,
            "T_a": round(t_a, 3),
            "T_m": round(t_m, 3),
            "rh": round(physics.rel_humidity(hum, t_a), 2),
            "soil": round(theta, 3),
            "S": round(s, 2),
            "T_out": round(t_out, 3),
            "heater_h": round(self._heater_s / 3600.0, 4),
        }

    def env(self, r: SensorReadings) -> dict:
        """`sim/env` payload (without `v`) for an external edge (mode B) from a sensor reading."""
        return {
            "ts": r.ts, "temp": r.temp, "hum": r.hum, "soil_raw": r.soil_raw,
            "lux": r.lux, "t_out": r.t_out, "h_out": r.h_out,
        }


def is_finite_state(x: physics.State) -> bool:
    """True if every state variable is a finite number (used by tests)."""
    return all(math.isfinite(v) for v in x)
