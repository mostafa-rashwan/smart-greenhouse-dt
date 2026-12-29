# Smart Greenhouse Climate Digital Twin (ghdt)

This project runs a digital twin of a small greenhouse: a program that follows the greenhouse through its sensors,
predicts the air temperature 30 minutes ahead, and switches the fan, heater, pump and grow light before the
temperature leaves the comfort band. It was built as a university IoT course project and is meant for students and
teachers who want to see the whole path from a microcontroller to a predictive controller.

**No physical greenhouse exists. Every reading and result here is simulated.** The ESP32 firmware is real C++ and
compiles, but it has only been run in the Wokwi simulator, never on a board.

![Node-RED twin page](report/figures/nodered_twin.jpg)

*The Twin page during a simulated day: the measured temperature, the twin's estimate, the forecast it made 30 minutes
earlier, and the next 30 minutes.*

**[Try it in your browser](https://mostafa-rashwan.github.io/smart-greenhouse-dt/demo/).** Nothing to install: the page
runs this repository's Python code for the greenhouse, the edge and the twin. It leaves out MQTT and the dashboards.

## How it works

- **Greenhouse simulator** (`ghdt.plant`): two thermal masses, humidity, soil moisture, clouds and sensor noise. The
  twin never sees its parameters; a test checks that the twin does not import it.
- **Edge**: samples every 5 s, applies safety rules and simple on/off control, and talks MQTT. It exists as a Python
  program and as ESP32 firmware, both written from the same specification (`contracts/edge_logic.md`).
- **Twin** (`ghdt.twin`): a first-order heat-balance model with five fitted parameters, a Kalman filter, a 30-minute
  forecast, a predictive controller, and a "what if I switch this on?" service.
- **Services**: Mosquitto (MQTT), InfluxDB (history), Grafana (charts), Node-RED Dashboard 2 (live view and control).

If the twin stops answering for 30 s, the edge falls back to its own rules.

![Architecture](report/figures/architecture.png)

## Quick start

You need Docker Desktop, Python 3.12, GNU make and bash (Git Bash on Windows). No hardware is needed.

```bash
git clone https://github.com/mostafa-rashwan/smart-greenhouse-dt.git
cd smart-greenhouse-dt
make setup      # creates .venv, installs the package, copies .env.example to .env
make demo       # starts the Docker services, then the simulator, twin and recorder at 10x speed
```

Open <http://localhost:1880/dashboard> (Node-RED) or <http://localhost:3000/d/greenhouse-dt> (Grafana). Ctrl-C stops the
Python programs and `make down` stops the containers; recorded data is kept.

Without Docker you can still run the tests (`make test`), the parameter fitting (`make calibrate`) and the control
experiments (`make experiments`). `make help` lists every command.

Set your own `TEAM_ID` in `.env` before using the Wokwi mode: it goes through a public MQTT broker, where anyone who
knows the ID can read the data and send commands. The local services have no login, or use the default passwords from
`.env.example`, so their ports are open on your own computer only.

To run the browser demo locally, serve the repository root with `python -m http.server 8000` and open
<http://localhost:8000/demo/>. It needs internet access, because Python for the browser (Pyodide) comes from a CDN.

## Run modes

| Mode | Physical layer | Edge | How |
|---|---|---|---|
| **A** Python live (default demo) | `ghdt.plant` | Python edge, same process | `make demo`, or `make sim` + `make twin` + `make recorder` |
| **B** Wokwi software-in-the-loop | `ghdt.plant` publishes `sim/env` | real firmware in Wokwi via HiveMQ | `make bridge-on`, `make sim-external`, `make fw-pack` (see `firmware/README.md`) |
| **C** Wokwi standalone | Wokwi sliders | real firmware | `make fw-pack`, paste into wokwi.com |
| **D** Batch (offline) | `ghdt.plant` | Python edge | `make calibrate`, `make experiments` (no broker, faster than real time) |

The twin always uses the message timestamp, so it behaves the same at any speed.

## Results

All numbers come from the simulator. The tables are in `report/tables/`; `make calibrate` and `make experiments`
produce them again.

**Forecast.** Error of the 30-minute temperature forecast (RMSE, °C). The target was below 1.0. "No change" assumes the
temperature will be the same in 30 minutes.

| Test | Rules in control | Twin in control |
|---|---|---|
| Validation day (E5 / E6) | 0.79 | 1.003 (just misses the target) |
| Ten new days, mean (range) | 0.73 (0.67 to 0.75) | 1.02 (0.97 to 1.16) |
| "No change" on the same ten days | 1.07 | 1.12 |

With the twin in control the forecast is only about 9 % better than "no change". Most of the remaining error comes just
after the heater switches, because a model with one temperature cannot follow the lamp and the slow thermal mass.

**Control.** The same 48 hours of weather, comfort band 18 to 30 °C:

| | No control | Edge rules | Twin |
|---|---|---|---|
| Degree-minutes outside the band | 7857 | 931 | 91 |
| Fan and heater switches | 714 | 62 | 46 |
| Heater on (hours) | 0 | 1.18 | 3.64 |

The twin keeps the temperature in the band much better but uses about three times the heating.

![Control comparison](report/figures/exp_control_temps.png)

**Speed.** On one computer, telemetry to forecast takes 26 ms on average and a command to its confirmation 27 ms. An earlier
run with the firmware in Wokwi, through a public broker, took 2.5 s for a command.

## Limits

- The errors show how well a simple model copies a more detailed simulator. They say nothing certain about a real
  greenhouse.
- The controller does not count energy, so extra heating costs it nothing.
- Only temperature is modelled. Humidity and soil moisture are measured and shown, and soil only triggers the pump.
- When the fan breaks, the twin's forecast alarm can come after the edge's own overheating alarm.
- With no other control, the edge's safety rule turns the fan on at 38 °C and off again just below it, which causes the
  714 switches above.
- The Wokwi run is manual and is skipped by the automatic tests.

## Tests

`make test` runs 176 unit and contract tests offline in about 20 seconds. `make test-int` runs 9 more against the Docker
services; one of them needs the firmware running in Wokwi and is skipped otherwise. `make fw-build` compiles the firmware
(the first run downloads the ESP32 toolchain).

## Repository map

| Path | What |
|---|---|
| `contracts/` | MQTT topics, JSON schemas, edge-logic spec, InfluxDB schema (the interfaces everything else follows) |
| `src/ghdt/plant/` | truth plant: physics, weather, sensors (never imported by the twin) |
| `src/ghdt/edge/` | Python virtual ESP32 |
| `src/ghdt/twin/` | model, Kalman filter, forecast, controller, what-if, MQTT service, `params.json` |
| `src/ghdt/calib/` | datasets, least-squares fit, validation |
| `src/ghdt/recorder/` | MQTT → InfluxDB + CSV |
| `src/ghdt/experiments/` | control comparison, ten-day check, what-if scenarios, latency |
| `firmware/` | ESP32 firmware (PlatformIO / Wokwi), circuit `diagram.json`, checker |
| `nodered/`, `grafana/`, `mosquitto/`, `docker/`, `docker-compose.yml` | services and dashboards |
| `report/` | chapters, figures, tables, schematic and diagram generators |
| `docs/` | `TASKS.md` (spec), `PLAN.md`, `NOTES.md` (decisions and verify logs), `RUNBOOK.md` (defence day) |
| `demo/` | browser demo (static page, runs the Python code with Pyodide) |
| `tests/` | unit, contract and integration tests |

## Credits

- Author: [mostafa-rashwan](https://github.com/mostafa-rashwan).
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
