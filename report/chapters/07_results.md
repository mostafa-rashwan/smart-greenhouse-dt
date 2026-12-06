# 7 Demo Results and Discussion

## 7.1 Live demonstration

The live loop (mode A) runs the plant, edge, twin and recorder at real time or 10x time-lapse with
`make demo`; mode B replaces the Python edge with the real firmware in Wokwi.

[[TODO: dashboard screenshots: Node-RED live page, twin page with a decision reason, Grafana measured vs
predicted (report/figures/nodered_*.png, grafana_*.png)]]

Mode B (software-in-the-loop) was run with the real firmware in Wokwi, reading the plant through `sim/env`
over broker.hivemq.com. The automated check (`tests/integration/test_wokwi_sil.py`) passed: telemetry every
5 s ± 1 s (13 samples), firmware temperature within 0.37 °C of the truth (13 pairs), and a fan command changed the
plant's temperature slope from +3.50 to −9.29 °C/h <!-- src: report/tables/latency_wokwi.md -->.

[[TODO: Wokwi screenshots (report/figures/wokwi_*.png, see firmware/SIL.md)]]

## 7.2 Twin accuracy

<!-- src: report/tables/calib_metrics.md -->
On unseen weather the live 30-minute forecast RMSE is **0.785 °C on E5** (rule mode) and **1.227 °C on E6**
(twin mode); the 1-step error is 0.373 and 0.477 °C. Section 5.6 gives the full table. The 1.0 °C target is
met on E5 and missed on E6. When no actuator switches inside the horizon the error is 0.487 (E5) and 0.586 °C
(E6); when one does it rises to 1.960 and 3.223 °C. The remaining error is structural: the one-node twin has
no thermal mass and no heater lag. For scale, the high-order GreenLight model reports about 1.7 to 2.0 °C
indoor-temperature RMSE on real data [10] (to verify), though against a real greenhouse, not a simulator.

## 7.3 Control comparison on identical weather

Three 48-hour runs from 2026-06-24 00:00 UTC with weather seed 777: X1 no control (edge safety still active),
X2 the edge's rule hysteresis, X3 the twin's predictive controller <!-- src: report/tables/exp_kpis.md -->.

| Run | Degree-minutes outside 18 to 30 °C | T max (°C) | T min (°C) | Fan + heater switches | Heater on (h) | Fan on (h) | Soil < 35 % (h) |
|---|---|---|---|---|---|---|---|
| X1 no control | 7856.81 | 37.82 | 15.07 | 714 | 0.00 | 0.50 | 40.01 |
| X2 rule | 930.52 | 29.89 | 15.97 | 62 | 1.18 | 13.49 | 0.00 |
| X3 twin | 108.65 | 29.55 | 17.22 | 30 | 3.93 | 17.15 | 0.00 |

![Control comparison](../figures/exp_control_temps.png)

*Figure 7.1: true air temperature and actuators for X1 to X3.*

- **Comfort:** predictive control reduces the excursion outside the band by 88 % relative to rules (931 to 109
  degree-minutes). Rules let the air cool below 16 °C before the heater reacts; the twin starts the heater when
  the 30-minute forecast falls below 17 °C, so the minimum rises from 15.97 to 17.22 °C.
- **Wear:** fan and heater switch 30 times instead of 62 thanks to the 120-s dwell and earlier, longer runs.
  (Counting all four actuators, rules switch 778 times because the grow light chatters around its lux band,
  versus 90 for the twin with a 300-s dwell <!-- src: report/tables/exp_kpis.md -->.)
- **Cost:** the twin uses more heater time (3.93 vs 1.18 h) because it keeps the night temperature inside the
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
| W1 fan ON 30 min at 13:00 | 28.03 | 29.20 | -1.17 | 0.62 |
| W2 heater ON 30 min at 03:00 | 19.36 | 21.40 | -2.04 | 1.82 |
| W3 fan failure at 12:00 (twin mode) | n/a | 40.63 | 7.26 | 8.25 |

- **W1** follows the measured path within 0.62 °C RMSE. In rule mode the fan was already on at 13:00, so the
  baseline and scenario coincide.
- **W2** predicts the direction and most of the size of the heater effect (baseline 16.14 °C, predicted
  19.36 °C, measured 21.40 °C) but under-predicts it, the same heater-transient error seen in E6.
- **W3:** at 12:00 the fan keeps being commanded but has no physical effect. The edge raised `OVERHEAT` 171 times
  once the air passed 35 °C; the twin's estimate drifted away from the measurement (path RMSE 8.25 °C)
  and its live 30-minute RMSE kept rising after 12:00 (Figure 7.3). The twin did *not* raise a
  forecast-overheat alarm: with a small process noise `q` the Kalman filter trusts its model, which still assumes
  a working fan, so its estimate lagged the measurement. The rising RMSE is the fault signature; an innovation
  test (residual beyond 3σ for N samples → `FAULT`) would turn it into an alarm and is listed as future work.

![What-if W2](../figures/exp_whatif_W2.png) ![Fan failure W3](../figures/exp_whatif_W3.png)

*Figure 7.3: W2 heater what-if and W3 fan failure.*

## 7.5 Latency and robustness

<!-- src: report/tables/latency.md -->

| Path | Mean (ms) | p95 (ms) | Max (ms) |
|---|---|---|---|
| telemetry → twin prediction received | 24.0 | 44.2 | 45.3 |
| command → state received | 27.5 | 52.2 | 52.6 |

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
Further limitations: the heater-transient error on E6 (target missed, 1.227 °C); the controller ignores energy
cost; fault detection relies on a human reading the RMSE; humidity and soil are monitored but not modelled by
the twin.
