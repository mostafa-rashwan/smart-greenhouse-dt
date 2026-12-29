# Slides outline (12 slides, about 10 minutes)

Numbers come from `report/tables/*.md`; figures from `report/figures/`.

**1. Title.** Smart Greenhouse Climate Digital Twin. Team, course, date.
*Notes:* "We built a twin that predicts greenhouse temperature 30 minutes ahead and acts on it, fully simulated."

**2. Problem.** Thermostats react late; small greenhouses swing several degrees in minutes. Goal: predict and act
early, stay safe if the model fails.
*Notes:* reactive vs predictive in one sentence; show a sketch of temperature crossing 30 °C before the fan.

**3. What is a digital twin.** Model + live data + feedback (model / shadow / twin distinction).
*Notes:* we are a twin in the strict sense: the twin commands the actuators.

**4. Architecture (figure `architecture.png`).** Five layers; modes A, B, C, D.
*Notes:* the plant is hidden; the same edge spec in Python and in firmware.

**5. Data flow and MQTT (figure `dataflow.png`).** 5-s telemetry, prediction as heartbeat, commands on change,
retained state; QoS choices.
*Notes:* why QoS 0 for telemetry, 1 for commands.

**6. Virtual hardware (figure `schematic.png`).** Wokwi circuit, schematic from `config.h`, BOM about 2135 EGP
reference, 12 V / 5 A supply.
*Notes:* honesty: nothing bought; the wiring table is generated and checked against the firmware.

**7. The model.** `dT/dt = a(u_fan)(T_out − T) + k_h·u_heater + g_l·L + b`; truth has two nodes on purpose.
*Notes:* explain why the fan multiplies the exchange term.

**8. Calibration and Kalman filter.** Blind least squares on E1 to E4; parameter recovery (fan 0.94, heater gain
1.00); KF q = 1e-3 (innovation likelihood), R = 0.09.
*Notes:* τ fits longer than the truth's air-only value because the twin absorbs the thermal mass.

**9. Accuracy (figures `calib_validation_E5.png`, `calib_rmse_vs_horizon.png`).** Live 30-min RMSE 0.792 °C (E5),
1.003 °C (E6); about 0.50 °C when nothing switches. Ten more days: 0.73 / 1.02 °C, persistence 1.07 / 1.12 °C.
*Notes:* honest about E6 missing the target and why.

**10. Control on identical weather (figure `exp_control_temps.png`).** 7857 / 931 / 91 degree-minutes; switches
62 → 46; heater hours 1.18 → 3.64.
*Notes:* comfort bought with energy; MPC with a cost term is next.

**11. What-if and failures (figures `exp_whatif_W2.png`, `exp_whatif_W3.png`).** W1 path RMSE 0.59 °C; W2 under-
predicts the heater; W3 fan failure → rising RMSE; twin killed → fallback within 30 s.
*Notes:* latency 26 ms mean telemetry → prediction.

**12. Conclusion and future work.** What simulation proves and does not; real ESP32 + DHT22, second model state,
innovation-based fault alarm, MPC.
*Notes:* invite questions; demo ready (`make demo`).
