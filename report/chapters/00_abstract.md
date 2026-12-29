# Abstract

<!-- Draft generated in T14 from report/tables/*.md. Every number has an HTML comment naming its table. -->

Greenhouse growers react to temperature after it has already left the comfort band. This project builds a
**digital twin** of a small greenhouse that predicts the air temperature 30 minutes ahead and uses that
prediction to act early. Because no hardware was purchased, the physical layer is a hidden higher-order
"truth" simulator (two thermal nodes, humidity, soil moisture, clouds and datasheet-based sensor noise). An
ESP32 edge node, in a Python copy and in real C++ firmware running in the Wokwi simulator, samples every 5 s and
publishes JSON over MQTT. The twin is a first-order lumped-capacitance model with five parameters identified
blind by least squares, corrected online by a scalar Kalman filter, and coupled to a predictive controller and a
what-if service. InfluxDB, Grafana and Node-RED Dashboard 2 show measured versus predicted values.

On a held-out 24-hour rule-mode run the live 30-minute forecast error is 0.79 °C RMSE
<!-- src: report/tables/calib_metrics.md, E5 rmse_30min_live 0.792 -->, below the 1.0 °C target; on the final
twin-controlled run it is 1.00 °C (1.003, just above the target) <!-- src: report/tables/calib_metrics.md --> because
the first-order model under-predicts heater transients. On ten further unseen days the means are 0.73 °C in rule mode
and 1.02 °C in twin mode, against 1.07 and 1.12 °C for simply assuming the temperature stays the same
<!-- src: report/tables/exp_seeds.md -->. Over 48 hours of identical weather, predictive control cut the time-weighted
excursion outside 18 to 30 °C from 931 to 91 degree-minutes compared with rule-based control, with fewer
fan and heater switches (62 to 46) and three times the heater hours (1.18 to 3.64) <!-- src: report/tables/exp_kpis.md -->. Telemetry-to-prediction latency is
26 ms on average <!-- src: report/tables/latency.md -->. The results validate the twin pipeline and the
identification method; agreement with a real greenhouse remains future work.

**Keywords:** digital twin, greenhouse climate, MQTT, Kalman filter, predictive control, ESP32, Wokwi.
