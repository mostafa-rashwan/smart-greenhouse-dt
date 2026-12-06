# Smart Greenhouse Digital Twin (ghdt)

Course project: a fully simulated greenhouse (physics-based "truth plant"), a virtual ESP32 edge
(Python or Wokwi firmware), MQTT, a Python digital twin with Kalman filter, 30-min forecast and
predictive control, InfluxDB/Grafana and a Node-RED dashboard.

Status: under construction (task by task, see `docs/TASKS.md`). Full README in T15.

```bash
make setup   # venv + pip install -e .[dev]
make test    # unit + contract tests (offline)
```
