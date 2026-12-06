# 8 Conclusion and Future Work

## 8.1 Conclusion

The project delivered a complete, closed-loop digital twin of a small greenhouse on a low-cost IoT
architecture: a simulated physical layer, an ESP32 edge (Python and real firmware), MQTT with versioned JSON
contracts, a calibrated first-order twin with a Kalman filter, 30-minute forecasts and a predictive controller,
and two dashboards. The objectives were met as follows:

1. **Five layers end to end:** working in live, Wokwi and batch modes; an integration test exercises the full
   loop including failure of the twin.
2. **Model accuracy:** five parameters identified blind; heater and fan effects recovered within 6 %
   <!-- src: report/tables/param_recovery.md -->. Live 30-minute RMSE 0.785 °C on the rule-mode validation
   (target met) and 1.227 °C on the twin-mode validation (target missed; structural heater-transient error)
   <!-- src: report/tables/calib_metrics.md -->.
3. **Synchronisation:** 5-s sampling, 24 ms mean telemetry-to-prediction latency
   <!-- src: report/tables/latency.md -->.
4. **Control:** on identical weather, predictive control reduced comfort-band excursion from 931 to 109
   degree-minutes and halved fan and heater switching versus rules <!-- src: report/tables/exp_kpis.md -->.
5. **Safety:** local safety rules and a 30-s watchdog fallback keep the greenhouse controlled when the twin is
   offline.

## 8.2 Future work

- **Physical validation:** build the reference circuit (Chapter 4), or at least an ESP32 + DHT22, and re-run the
  same calibration on real data (`SENSOR_SOURCE=SRC_HW`).
- **Better model:** add a second (thermal-mass) state and heater lag to the twin, or a grey-box correction
  learned from residuals, to remove the night-time heater-transient error.
- **Fault detection:** an innovation (residual) test to raise a `FAULT` alarm automatically, as W3 showed is
  needed; adaptive `q` so the filter follows a changed plant faster.
- **Optimal control:** replace forecast thresholds by MPC with an energy cost term.
- **Humidity and soil twins:** extend the model beyond temperature.
- **Deployment:** TLS and authentication on MQTT, and OTA firmware updates.
