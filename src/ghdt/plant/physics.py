"""Truth-plant differential equations (section 6.1) and a 4th-order Runge-Kutta step.

Why: this is the "real physics" of our virtual greenhouse. It is deliberately richer than the
twin's first-order model (two thermal nodes, heater warm-up, humidity, soil water), so the
twin has a realistic model mismatch to cope with, as it would with a real greenhouse.

State x = (T_a air degC, T_m thermal mass degC, eta heater output 0..1,
           W absolute humidity g/m3, theta soil moisture %, theta_s sensed soil %).
Inputs u = (fan 0/1, heater 0/1, pump 0/1, grow 0..100).
Weather w = (T_out degC, RH_out %, S W/m2).
Plain floats/tuples (no numpy) keep a 24-h run at 1-s steps well under a second.
"""

from __future__ import annotations

import math

from ghdt.plant.params import PhysicsParams

State = tuple[float, float, float, float, float, float]
Inputs = tuple[float, float, float, float]
WeatherSample = tuple[float, float, float]


def e_sat(t: float) -> float:
    """Saturation vapour pressure in hPa (Magnus formula)."""
    return 6.112 * math.exp(17.62 * t / (243.12 + t))


def w_sat(t: float) -> float:
    """Saturation absolute humidity in g/m3 at temperature `t` degC."""
    return 216.7 * e_sat(t) / (t + 273.15)


def rel_humidity(w: float, t: float) -> float:
    """Relative humidity % from absolute humidity `w` g/m3 and temperature `t`."""
    return 100.0 * w / w_sat(t)


def derivatives(x: State, u: Inputs, w: WeatherSample, p: PhysicsParams) -> State:
    """Time derivatives dx/dt of the truth plant."""
    t_a, t_m, eta, hum, theta, theta_s = x
    fan, heater, pump, grow = u
    t_out, rh_out, s = w

    exchange = (1.0 + p.kappa_f * fan) / p.tau_env  # fan multiplies air exchange
    sun = 1.0 + s / 600.0
    w_out = rh_out / 100.0 * w_sat(t_out)

    dt_a = (
        (t_out - t_a) * exchange
        + (t_m - t_a) / p.tau_am
        + p.k_h * eta
        + p.g_s * s
        + p.g_g * grow / 100.0
    )
    dt_m = (t_a - t_m) / p.tau_ma + p.g_ms * s
    deta = (heater - eta) / p.tau_h
    dw = (w_out - hum) * exchange + p.e_s * (theta / 100.0) * sun
    et = p.e_t * p.soil_dry_multiplier * sun * max(0.2, 1.0 + (t_a - 20.0) / 20.0)
    dtheta = p.q_p * pump - et - p.d_r * max(0.0, theta - 70.0)
    dtheta_s = (theta - theta_s) / p.tau_soil
    return dt_a, dt_m, deta, dw, dtheta, dtheta_s


def _clamp(x: State) -> State:
    """Keep the state physical: humidity below saturation, fractions and % in range."""
    t_a, t_m, eta, hum, theta, theta_s = x
    hum = min(max(hum, 0.0), w_sat(t_a))
    eta = min(max(eta, 0.0), 1.0)
    theta = min(max(theta, 0.0), 100.0)
    theta_s = min(max(theta_s, 0.0), 100.0)
    return t_a, t_m, eta, hum, theta, theta_s


def rk4_step(x: State, u: Inputs, w: WeatherSample, p: PhysicsParams, dt: float) -> State:
    """Advance `x` by `dt` seconds with classic RK4 (inputs and weather held constant)."""
    k1 = derivatives(x, u, w, p)
    x2 = tuple(xi + 0.5 * dt * ki for xi, ki in zip(x, k1, strict=True))
    k2 = derivatives(x2, u, w, p)  # type: ignore[arg-type]
    x3 = tuple(xi + 0.5 * dt * ki for xi, ki in zip(x, k2, strict=True))
    k3 = derivatives(x3, u, w, p)  # type: ignore[arg-type]
    x4 = tuple(xi + dt * ki for xi, ki in zip(x, k3, strict=True))
    k4 = derivatives(x4, u, w, p)  # type: ignore[arg-type]
    new = tuple(
        xi + dt / 6.0 * (a + 2.0 * b + 2.0 * c + d)
        for xi, a, b, c, d in zip(x, k1, k2, k3, k4, strict=True)
    )
    return _clamp(new)  # type: ignore[arg-type]
