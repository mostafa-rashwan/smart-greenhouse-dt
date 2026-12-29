# 7 Demo Results and Discussion

## 7.1 Live demonstration

The live loop (mode A) runs the plant, edge, twin and recorder at real time or 10x time-lapse with
`make demo`; mode B replaces the Python edge with the real firmware in Wokwi.

![Node-RED live page](../figures/nodered_live.jpg)

*Figure 7.0: the Live page during a simulated day. The status box gives the time of the last reading and says that
the data is simulated.*

![Node-RED twin page](../figures/nodered_twin.jpg)

*Figure 7.0b: the Twin page: measured value, estimate, the forecast made 30 minutes earlier and the next 30 minutes.*

Mode B (software-in-the-loop) was run with the real firmware in Wokwi, reading the plant through `sim/env`
over broker.hivemq.com. The automated check (`tests/integration/test_wokwi_sil.py`) passed: telemetry every
5 s ± 1 s (13 samples), firmware temperature within 0.37 °C of the truth (13 pairs), and a fan command changed the
plant's temperature slope from +3.50 to −9.29 °C/h <!-- src: report/tables/latency_wokwi.md -->.

## 7.2 Twin accuracy

<!-- src: report/tables/calib_metrics.md -->
On unseen weather the live 30-minute forecast RMSE is **0.792 °C on E5** (rule mode) and **1.003 °C on E6**
(twin mode); the 1-step error is 0.169 and 0.166 °C. Section 5.6 gives the full table. The 1.0 °C target is
met on E5 and just missed on E6. When no actuator switches inside the horizon the error is 0.510 (E5) and 0.499 °C
(E6); when one does it rises to 2.098 and 2.439 °C. The remaining error is structural: the one-node twin has
no thermal mass and no heater lag. For scale, the high-order GreenLight model reports about 1.7 to 2.0 °C
indoor-temperature RMSE on real data [10] (to verify), though against a real greenhouse, not a simulator.

One day per mode says little about spread, so both modes were also run on ten days with new seeds (501 to 510), used
for nothing else <!-- src: report/tables/exp_seeds.md -->. "Persistence" assumes the temperature in 30 minutes equals
the one measured now; a forecast that cannot beat it is not useful.

| Mean (min to max) over ten days | Rule mode | Twin mode |
|---|---|---|
| 30-min RMSE, twin (°C) | 0.73 (0.67 to 0.75) | 1.02 (0.97 to 1.16) |
| 30-min RMSE, persistence (°C) | 1.07 (1.02 to 1.09) | 1.12 (1.07 to 1.17) |
| degree-minutes outside 18 to 30 °C | 468 (438 to 497) | 59 (47 to 69) |
| fan + heater switches | 27.4 (20 to 32) | 22.0 (18 to 28) |
| heater on (h) | 0.55 | 1.76 |

In rule mode the twin is about 32 % better than persistence. In twin mode it is only about 9 % better and its mean
misses the 1.0 °C target: good control keeps the temperature nearly flat, which makes persistence hard to beat, and
the remaining error sits in the heater pulses.

## 7.3 Control comparison on identical weather

Three 48-hour runs from 2026-06-24 00:00 UTC with weather seed 777: X1 no control (edge safety still active),
X2 the edge's rule hysteresis, X3 the twin's predictive controller <!-- src: report/tables/exp_kpis.md -->.

| Run | Degree-minutes outside 18 to 30 °C | T max (°C) | T min (°C) | Fan + heater switches | Heater on (h) | Fan on (h) | Soil < 35 % (h) |
|---|---|---|---|---|---|---|---|
| X1 no control | 7856.81 | 37.82 | 15.07 | 714 | 0.00 | 0.50 | 40.01 |
| X2 rule | 930.52 | 29.89 | 15.97 | 62 | 1.18 | 13.49 | 0.00 |
| X3 twin | 91.49 | 29.55 | 17.37 | 46 | 3.64 | 17.24 | 0.00 |

![Control comparison](../figures/exp_control_temps.png)

*Figure 7.1: true air temperature and actuators for X1 to X3.*

- **Comfort:** predictive control reduces the excursion outside the band by 90 % relative to rules (931 to 91
  degree-minutes). Rules let the air cool below 16 °C before the heater reacts; the twin starts the heater when
  the 30-minute forecast falls below 17 °C, so the minimum rises from 15.97 to 17.37 °C.
- **Wear:** fan and heater switch 46 times instead of 62 thanks to the 120-s dwell and earlier, longer runs. With the earlier
  `q = 1e-6` the count was 30: a slower estimate switched less but was further from the true temperature.
  (Counting all four actuators, rules switch 778 times because the grow light chatters around its lux band,
  versus 108 for the twin with a 300-s dwell <!-- src: report/tables/exp_kpis.md -->.)
- **Cost:** the twin uses more heater time (3.64 vs 1.18 h) because it keeps the night temperature inside the
  band instead of letting it sag; comfort is bought with energy. A cost term would be the next step (MPC).
- **X1** shows why control is needed: 37.8 °C at midday, and the 714 fan switches are the edge's safety rule
  forcing the fan at 38 °C, not control.

![KPIs](../figures/exp_kpis.png)

*Figure 7.2: KPIs side by side.*

## 7.4 What-if scenarios

Before forcing an actuator for 30 minutes, the twin was asked "what if?"; the answer is compared with what
happened <!-- src: report/tables/exp_whatif.md -->.

| Scenario | Predicted end (°C) | Measured end (°C) | End error (°C) | Path RMSE (°C) |
|---|---|---|---|---|
| W1 fan ON 30 min at 13:00 | 28.05 | 29.20 | -1.15 | 0.59 |
| W2 heater ON 30 min at 03:00 | 19.00 | 21.40 | -2.40 | 2.20 |
| W3 fan failure at 12:00 (twin mode) | n/a | 40.63 | 6.40 | 7.24 |

- **W1** follows the measured path within 0.59 °C RMSE. In rule mode the fan was already on at 13:00, so the
  baseline and scenario coincide: this run checks the forecast, not the effect of the fan.
- **W2** predicts the direction and most of the size of the heater effect (baseline 15.78 °C, predicted
  19.00 °C, measured 21.40 °C) but under-predicts it, the same heater-transient error seen in E6. The
  path error was 1.82 °C with `q = 1e-6`; that filter started the forecast from a warmer estimate, which hid part of
  the model error.
- **W3:** at 12:00 the fan keeps being commanded but has no physical effect. The edge raised `OVERHEAT` 171 times
  once the air passed 35 °C. The twin's forecast still assumes a working fan, so it stayed too low (path RMSE
  7.24 °C), but its estimate follows the sensor and it raised `FORECAST_OVERHEAT` 11 times. (With `q = 1e-6` it raised
  none, because the estimate itself drifted away from the measurement.) The forecast alarm is a sign of the fault, not
  an early warning: in a check on other weather seeds it came about 50 minutes after the edge's own `OVERHEAT`.
  The rising RMSE is the fault signature; an innovation test (residual beyond 3σ for N samples → `FAULT`) would turn it into an alarm and is listed as future work.

![What-if W2](../figures/exp_whatif_W2.png) ![Fan failure W3](../figures/exp_whatif_W3.png)

*Figure 7.3: W2 heater what-if and W3 fan failure.*

## 7.5 Latency and robustness

<!-- src: report/tables/latency.md -->

| Path | Mean (ms) | p95 (ms) | Max (ms) |
|---|---|---|---|
| telemetry → twin prediction received | 25.6 | 43.8 | 46.6 |
| command → state received | 27.0 | 47.2 | 48.6 |

Both are far below the 5-s sampling period, so the twin is synchronised within one sample. Via the public
broker with Wokwi, command → state took 2525 ms mean (p50 2446, max 7719 ms, n = 10)
<!-- src: report/tables/latency_wokwi.md -->: dominated by the round trip to HiveMQ and Wokwi's simulated network,
still acceptable for a 5-s loop with 30-min dynamics.

The end-to-end integration test checks, against the running services: 5-s cadence with at least 95 % of samples
answered by a prediction; twin commands accepted only in twin mode; dashboard commands switching to manual and
twin commands then rejected; the twin killed → `TWIN_OFFLINE` and fallback within the 30-s watchdog, restarted
→ fallback cleared; data present in InfluxDB. It passed twice in a row (`docs/NOTES.md`, T10).

## 7.6 What a simulated plant can and cannot prove

**It can prove** that the full twin pipeline works end to end (acquisition, MQTT, model update, forecast,
two-way control, storage, dashboards, what-if); that blind least-squares identification recovers physically
meaningful parameters from noisy data (Section 5.3), something impossible to check on a real greenhouse; that
predictive control beats rules on *identical* weather; and that the edge stays safe when the twin dies.

**It cannot prove** that a first-order model fits a *real* greenhouse (the RMSE is measured against a synthetic
truth), real sensor behaviour beyond what was modelled (drift, corrosion, Wi-Fi drop-outs), or real actuator
power and safety.

**Limitations.** Because no physical prototype was built, the physical layer was replaced by a higher-order
virtual greenhouse whose parameters are hidden from the twin. The twin's first-order model was calibrated blind
on noisy synthetic sensor data and validated on separate experiments with different weather. The reported RMSE
therefore quantifies identification quality and structural model error, not agreement with a real greenhouse.
Further limitations: the heater-transient error on E6 (target just missed, 1.003 °C, and 1.02 °C on average over ten days); the controller ignores energy
cost; fault detection relies on a human reading the RMSE; humidity and soil are monitored but not modelled by
the twin.
