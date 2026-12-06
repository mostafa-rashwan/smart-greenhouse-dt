# Smart Greenhouse Climate Digital Twin (ghdt)

A digital twin of a small greenhouse that **predicts the air temperature 30 minutes ahead and acts on it**.
Course IoT project (Catalogue Project 1), built in two days, **fully simulated: nothing was purchased**.

- A hidden physics simulator (2 thermal nodes, humidity, soil, clouds, datasheet sensor noise) plays the greenhouse.
- An ESP32 edge (Python copy, or real C++ firmware running in Wokwi) samples every 5 s and talks MQTT.
- The twin (first-order model + Kalman filter + 30-min forecast + predictive controller + what-if) runs in Python.
- InfluxDB + Grafana and Node-RED Dashboard 2 show measured vs predicted values and let you control it.

![Architecture](report/figures/architecture.png)

## Quick start

Needs Docker Desktop, Python 3.12, GNU make and bash (Git Bash on Windows).

```bash
cp .env.example .env      # then set a unique TEAM_ID, e.g. gh-x7k2q
make setup                # venv + pip install -e .[dev]
make up                   # Mosquitto, InfluxDB, Grafana, Node-RED (waits until healthy)
make demo                 # sim + twin + recorder at 10x, twin mode; Ctrl-C to stop
# open http://localhost:1880/dashboard (Node-RED) and http://localhost:3000 (Grafana, dashboard "greenhouse-dt")
make down                 # stop the containers (data is kept)
```

`make help` lists every target. `make test` runs the offline unit + contract tests; `make release-check` runs
everything (lint, tests, services, integration tests, calibration, a short experiment, firmware build).

## Run modes

| Mode | Physical layer | Edge | How |
|---|---|---|---|
| **A** Python live (default demo) | `ghdt.plant` | Python edge, same process | `make demo`, or `make sim` + `make twin` + `make recorder` |
| **B** Wokwi software-in-the-loop | `ghdt.plant` publishes `sim/env` | real firmware in Wokwi via HiveMQ | `make bridge-on`, `make sim-external`, `make fw-pack` (see `firmware/README.md`) |
| **C** Wokwi standalone | Wokwi sliders | real firmware | `make fw-pack`, paste into wokwi.com |
| **D** Batch (offline) | `ghdt.plant` | Python edge | `make calibrate`, `make experiments` (no broker, faster than real time) |

The twin always uses the message timestamp, so it behaves the same at any speed.

## Results

From `report/tables/` (regenerate with `make calibrate` / `make experiments`):

| What | Result |
|---|---|
| Live 30-min forecast RMSE, rule-mode validation (E5) | **0.785 °C** (target < 1.0 met) |
| Live 30-min forecast RMSE, twin-mode validation (E6) | **1.227 °C** (target missed: first-order model under-predicts heater transients) |
| 1-step RMSE (E5 / E6) | 0.373 / 0.477 °C |
| Parameter recovery | fan multiplier 2.82 vs 3 (truth), heater steady gain 10.76 vs 10.8 °C |
| Degree-minutes outside 18 to 30 °C, 48 h same weather | no control 7857, rules 931, **twin 109** |
| Fan + heater switches (rules → twin) | 62 → 30 |
| Latency, telemetry → prediction / command → state | 24.0 / 27.5 ms mean (local broker) |

Limits: the RMSE is measured against a simulated greenhouse whose parameters are hidden from the twin; it shows
identification quality and structural model error, not agreement with a real greenhouse. See
`report/chapters/07_results.md`, section 7.6.

## Repository map

| Path | What |
|---|---|
| `contracts/` | MQTT topics, JSON schemas, edge-logic spec, InfluxDB schema (the interfaces everything else follows) |
| `src/ghdt/plant/` | truth plant: physics, weather, sensors (never imported by the twin) |
| `src/ghdt/edge/` | Python virtual ESP32 |
| `src/ghdt/twin/` | model, Kalman filter, forecast, controller, what-if, MQTT service, `params.json` |
| `src/ghdt/calib/` | datasets, least-squares fit, validation |
| `src/ghdt/recorder/` | MQTT → InfluxDB + CSV |
| `src/ghdt/experiments/` | control comparison, what-if scenarios, latency |
| `firmware/` | ESP32 firmware (PlatformIO / Wokwi), circuit `diagram.json`, checker |
| `nodered/`, `grafana/`, `mosquitto/`, `docker/`, `docker-compose.yml` | services and dashboards |
| `report/` | chapters, figures, tables, schematic and diagram generators, slides outline, video script, Q&A |
| `docs/` | `TASKS.md` (spec), `PLAN.md`, `NOTES.md` (decisions and verify logs), `RUNBOOK.md` (defence day) |
| `tests/` | unit, contract and integration tests |

## Credits

- Course catalogue templates A.1 to A.3, used as the starting structure (for example, template A.2's RMSE list
  became bounded rolling windows in `ghdt.twin.metrics`).
- Libraries and tools: paho-mqtt, NumPy, SciPy, pandas, matplotlib, influxdb-client, jsonschema, schemdraw;
  Eclipse Mosquitto, InfluxDB, Grafana, Node-RED with `@flowfuse/node-red-dashboard`; PlatformIO, Arduino-ESP32,
  ArduinoJson, PubSubClient, DHT sensor library, Adafruit SSD1306; Wokwi; mermaid-cli.

## AI-use statement

All code in this repository was written by an AI coding assistant (Claude Code), one task per session, from a
written specification and frozen interface contracts prepared by the team. The team defined the requirements,
reviewed the code, ran every verification step and is responsible for the design decisions recorded in
`docs/NOTES.md`. The report draft was also AI-generated from the measured tables and is being reviewed and
completed by the team; every reference is marked UNVERIFIED until a team member has checked it.
