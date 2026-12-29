# 5 Modelling and Twin Development

## 5.1 Two models on purpose

The twin must never be graded against itself. The hidden **truth plant** is therefore richer than the twin:

**Truth (2 thermal nodes, hidden):**

    dT_a/dt = (T_out − T_a)(1 + κ_f·u_fan)/τ_env + (T_m − T_a)/τ_am + k_h·η + g_s·S + g_g·u_grow/100
    dT_m/dt = (T_a − T_m)/τ_ma + g_ms·S
    dη/dt   = (u_heater − η)/τ_h

with air temperature `T_a`, a thermal mass `T_m` (soil, pots, frame), a heater lamp that warms up with time
constant `τ_h` = 60 s, solar irradiance `S` from a seeded clear-sky curve times an Ornstein-Uhlenbeck cloud
factor, plus humidity and soil-moisture states. Sensors add datasheet-based noise (DHT22: bias +0.2 °C, σ 0.15
°C, 0.1 °C resolution, 0.2 % missing reads), and timestamps jitter by ±50 ms.

**Twin (1 node, the catalogue's first-order lumped-capacitance model):**

    dT/dt = a(u_fan)·(T_out − T) + k_h·u_heater + g_l·L + b,      a(u_fan) = (1 + c_f·u_fan)/τ

with `L` the measured light in klux. The five parameters have a physical reading: `τ` envelope time constant,
`c_f` how much the fan multiplies air exchange, `k_h` heater heating rate, `g_l` heating per klux of light,
`b` unmodelled bias.

**Why the fan multiplies the exchange term:** the fan does not cool the air directly; it replaces inside air
with outside air faster. Heat loss is proportional to `(T_out − T)` times the air-exchange rate, so the fan
scales the coefficient `a`. When it is hotter outside the fan warms the greenhouse, which a model with an
additive "fan cooling" term would get wrong.

The structural mismatch (no thermal mass, no heater lag, light as a proxy for sun) is deliberate: it makes the
reported RMSE a real measure of model error instead of zero by construction.

## 5.2 Exact discretisation

Inputs are held constant between samples (zero-order hold), so the linear ODE has a closed-form step:

    T_eq = T_out + (k_h·u_heater + g_l·L + b)/a
    T(t + Δ) = T_eq + (T(t) − T_eq)·exp(−a·Δ)

This is exact for any `Δ`, so missing or irregular samples need no special handling, and the same code runs in
real time, time-lapse and batch.

## 5.3 Parameter identification

Four training experiments were generated in batch mode with different weather seeds: E1 free response (24 h),
E2 heater steps at night (4 h), E3 fan steps at midday (4 h), E4 random fan/heater switching (12 h). The fitter
never sees the truth parameters (a test enforces the import boundary).

1. **Equation error:** linear least squares on finite differences `ΔT/Δt` gives an initial guess.
2. **Output error:** simulate the twin over each experiment from measured inputs and minimise the residuals
   with `scipy.optimize.least_squares` (soft-L1 loss, bounds, 5 starts).
3. **Uncertainty:** standard errors from the Jacobian, `cov = s²(JᵀJ)⁻¹`.

<!-- src: report/tables/calib_params.md -->

| Parameter | Fitted value | Std. error | Meaning |
|---|---|---|---|
| τ | 5061.08 s | 47 | envelope time constant (≈ 84 min) |
| c_f | 2.81579 | 0.0577 | fan multiplies air exchange by 1 + c_f ≈ 3.8 |
| k_h | 0.00212526 °C/s | 5.98e-05 | heater heating rate |
| g_l | 6.19927e-05 °C/s per klux | 4.95e-07 | light/solar gain |
| b | 0.00010497 °C/s | 8.6e-06 | bias |

Open-loop training RMSE: E1 0.332, E2 1.199, E3 1.392, E4 1.835 °C <!-- src: report/tables/calib_params.md -->.

**Parameter recovery** (possible only in simulation) <!-- src: report/tables/param_recovery.md -->:

| Quantity | Truth-derived | Fitted | Ratio |
|---|---|---|---|
| fan exchange multiplier c_f | 3 | 2.816 | 0.94 |
| heater steady gain k_h·τ (°C) | 10.8 | 10.76 | 1.00 |
| fan-on heater gain (°C) | 2.7 | 2.819 | 1.04 |
| time constant τ (s) | 900 | 5061 | 5.62 |

The steady-state gains and the fan effect are recovered within 6 %. The time constant is not, and should not
be: the truth's 900 s is the air-only envelope, while the one-node twin must also absorb the slow thermal mass,
so it fits a longer effective time constant. This is the structural error made visible.

## 5.4 Data assimilation: scalar Kalman filter

Each 5-s sample runs one predict/update cycle:

    predict:  x⁻ = step(x, Δ),   φ = exp(−a·Δ),   P⁻ = φ²·P + q·Δ
    update:   K = P⁻/(P⁻ + R),   x = x⁻ + K·(z − x⁻),   P = (1 − K)·P⁻

`R = 0.09 °C²` (σ 0.3 °C, DHT22 accuracy ±0.5 °C taken as about 2σ with 0.15 °C noise) and `q = 1e-3 °C²/s`,
chosen from a grid by maximum likelihood of the one-step innovations on the training runs E1 to E4
<!-- src: report/tables/calib_params.md -->.
A missing reading means predict only; a gap over 60 s resets `P = 1`. The innovation `z − x⁻` gives the 1-step
error. An earlier version used `q = 1e-6`, picked because it gave the best 30-minute forecast on E4. That made the
filter trust the model so much that its estimate was further from the true air temperature than the raw sensor
(RMSE 0.39 °C on E5 and 0.49 °C on E6, against 0.25 °C for the sensor). With `q = 1e-3` it is about 0.21 °C on both,
so the filter now does its job. The truth is used here only to check the filter, never to tune it.

## 5.5 Forecast and the matured-forecast RMSE

Every sample the twin forecasts 30 minutes ahead in 60-s steps from the filtered state. Outdoor temperature is
extrapolated with the last 15 minutes' trend (clipped to ±2 °C/h) and light with the 5-minute mean.
The forecast follows the **active control policy** inside the horizon: in rule mode (or in fallback) it
simulates the edge's hysteresis, in twin mode a copy of the twin's own controller, and in manual mode the
actuators are held. A second forecast with everything off (`t_pred_h_off`) is the controller's decision input.

**RMSE definition.** Each forecast is stored with its target time `issue + 30 min`. When the measurement for
that time arrives (±5 s), the pair (forecast, measurement) enters a rolling window of the last 360 matured
pairs, and

    rmse_h = sqrt( mean( (T_pred(t | t − 30 min) − T_meas(t))² ) )

This is the error a user of the live twin actually experiences, not an in-sample fit.

## 5.6 Validation

Validation uses two experiments never used in fitting, each with a new weather seed: **E5** rule-mode closed
loop and **E6** twin-mode closed loop, 24 h each <!-- src: report/tables/calib_metrics.md -->.

| Metric (°C) | E5 | E6 |
|---|---|---|
| 1-step RMSE | 0.169 | 0.166 |
| open-loop simulation RMSE | 0.560 | 0.617 |
| **30-min RMSE, live twin** | **0.792** | **1.003** |
| 30-min RMSE, actuators held | 1.144 | 1.266 |
| 30-min RMSE when no controller switched | 0.510 | 0.499 |
| 30-min RMSE when a controller switched | 2.098 | 2.439 |
| bias at 30 min | 0.033 | 0.040 |

The target (< 1.0 °C) is met on E5 and just missed on E6. The split by switching shows where the error lives: when no
actuator switches inside the horizon the twin is within about 0.5 °C; the error is concentrated in
heater transients at night, where the truth's lamp lag and thermal mass make the air overshoot after a pulse faster than a
one-node model can (Figure 7.1, night-time heater pulses). Holding the actuators constant (the naive forecast)
is 44 % worse on E5 and 26 % worse on E6, which justifies the policy-aware forecast.

![Validation E5](../figures/calib_validation_E5.png)

*Figure 5.1: E5 measured vs twin estimate vs forecast made 30 minutes earlier.*

![RMSE vs horizon](../figures/calib_rmse_vs_horizon.png)

*Figure 5.2: RMSE against forecast horizon (5 to 60 min).*
