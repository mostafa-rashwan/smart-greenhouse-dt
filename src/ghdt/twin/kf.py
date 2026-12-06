"""Scalar Kalman filter for the twin's air temperature (section 6.3).

Why: the sensor is noisy and the model is imperfect. The Kalman filter is "a weighted average of
model and sensor, where the weights come from their uncertainties": P is how unsure we are about
the model's estimate, R how noisy the sensor is, and the gain K = P/(P+R) decides how far to move
toward each new measurement.

    Predict:  x⁻ = step(x, Δ),  φ = exp(−a·Δ),  P⁻ = φ²·P + q·Δ
    Update:   K = P⁻/(P⁻ + R),  x = x⁻ + K·(z − x⁻),  P = (1 − K)·P⁻
A failed read (z = None) only predicts; a gap Δ > 60 s resets P = 1 (we no longer trust x).
The innovation z − x⁻ is the one-step-ahead prediction error that feeds `rmse_1step`.
"""

from __future__ import annotations

import math

from ghdt.twin.model import ModelParams, exchange_rate, step_zoh

GAP_S = 60.0


class ScalarKF:
    """One-state Kalman filter around the twin model."""

    def __init__(self, p: ModelParams, q: float = 1e-4, r: float = 0.09,
                 x0: float | None = None, p0: float = 1.0) -> None:
        self.p = p
        self.q = q
        self.r = r
        self.x = x0
        self.P = p0
        self.x_prior: float | None = None
        self.innovation: float | None = None

    @property
    def initialised(self) -> bool:
        """False until the first measurement has set the state."""
        return self.x is not None

    def predict(self, dt: float, inputs: tuple[float, float, float, float]) -> float | None:
        """Propagate over `dt` s with `inputs = (u_fan, u_heater, t_out, lux)`; return x⁻."""
        self.innovation = None
        if self.x is None:
            self.x_prior = None
            return None
        u_fan, u_heater, t_out, lux = inputs
        self.x = step_zoh(self.x, dt, u_fan, u_heater, t_out, lux, self.p)
        phi = math.exp(-exchange_rate(u_fan, self.p) * dt)
        self.P = phi * phi * self.P + self.q * dt
        if dt > GAP_S:
            self.P = 1.0
        self.x_prior = self.x
        return self.x

    def update(self, z: float | None) -> float | None:
        """Correct with measurement `z` (None = predict only); return the innovation z − x⁻."""
        if z is None:
            self.innovation = None
            return None
        if self.x is None:  # first measurement initialises the filter
            self.x = float(z)
            self.P = self.r
            self.innovation = None
            return None
        innov = float(z) - self.x
        k = self.P / (self.P + self.r)
        self.x = self.x + k * innov
        self.P = (1.0 - k) * self.P
        self.innovation = innov
        return innov
