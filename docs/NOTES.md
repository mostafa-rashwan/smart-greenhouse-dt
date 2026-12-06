# Build notes (append-only; one section per task)

Each task appends: decisions where the spec was silent, Windows adaptations, the Verify result, open issues,
and any `CONTRACT-CHANGE REQUEST`.

## T00: Repo bootstrap and contracts (2026-12-06)
- Decisions:
  - Windows-native (Git Bash + GNU make 4.4); Makefile picks `.venv/Scripts` vs `.venv/bin` and `py -3.12` vs `python3`.
  - `make setup` also copies `.env.example` to `.env` if missing. Local `.env` has a random `TEAM_ID` (gh-xxxxxx).
  - Schemas: `cmd` allows an optional `decision` object (twin commands carry `decision.reason`, 6.5);
    `state.last_cmd` may be `null` before the first command; `alarm.severity` ∈ info|warn|crit; `alarm.src` ∈ edge|twin.
  - `contracts/edge_logic.md` pins details 6.6 leaves open: safety order, pump trip at ≥ 30 s measured from turn-on
    with the requested pump reset, lockout ends at ts ≥ trip+60 s, grow uses the UTC hour and has no edge dwell,
    null temp holds fan/heater rule requests, default boot mode `rule`. 24 executable scenario rows (E01..E24).
  - Extra unit test `tests/unit/test_common.py` for settings/topics/clock/ids.
  - `platformio==6.2.0` added to the `dev` extra so `make setup` gives `pio`.
- Verify: `make setup && make test && ghdt-twin && ghdt-sim` → 37 passed; both scripts print "not implemented" and exit 0;
  all 5 console scripts installed; `ruff check src tests` clean.
- Open issues: none.

## T01: Virtual greenhouse physics, weather and sensors (2026-12-06)
- Decisions:
  - Physics uses plain Python floats/tuples (no numpy in the inner loop): 24 h at 1-s RK4 steps takes ~1.3 s CPU.
  - Weather and inputs are held constant over each 1-s RK4 sub-step (zero-order hold); OU processes use the exact
    discrete update and start from their stationary distribution. Hour of day is UTC.
  - `soil_dry_multiplier` scales evapotranspiration `e_t`. `fan_effective=False` makes the plant ignore the fan.
  - Test (b) "rise 9.5 to 11.5 degC" is read as indoor excess over the frozen T_out after 6 h (got ~10.6 degC);
    measuring from the +2 degC initial state would contradict the 10.8 degC steady state in the 6.1 table.
  - Separate seeded RNG streams for weather and sensors (`default_rng([seed, k])`).
  - Extra: `Plant.env(reading)` builds the `sim/env` payload for mode B; `truth()["heater_h"]` = cumulative heater ON-hours.
- Verify: `pytest tests/unit -k plant -q` → 13 passed; `from ghdt.plant.plant import Plant` OK; ruff clean. (T02 later sped the inner loop up: 24 h ≈ 1.1 s CPU.)
- Open issues: with sun the soil dries ~2 to 3 %/h, so a 24 h run with no pump reaches 0 % (expected: the pump fixes it).

## T02: Virtual ESP32 edge logic and simulator runtime (2026-12-06)
- Decisions:
  - Edge keeps a *requested* actuator set (owned by the active mode) and an *effective* set (requested + safety);
    telemetry/state always report the effective set. Exactly as pinned in `contracts/edge_logic.md`.
  - `--duration-s` is **wall-clock** seconds (sim time = duration × speed), so `--speed 20 --duration-s 60`
    gives the ~240 telemetry messages the acceptance expects; with `--speed 0` it is sim seconds.
  - Extra CLI flags: `--mode {manual,rule,twin}` (edge boot mode, default rule), `--offline` (no MQTT, batch/tests),
    `--log-level`. Commands are handled at the plant's current sim time, on the sim thread (queue from paho thread).
  - `--edge external`: no status LWT from the plant (the firmware owns `status`); actuators come from `state.act`.
  - Small speed-up to T01's inner loop (pre-drawn weather normals, list-comprehension RK4); results stay seeded and
    deterministic, test (h) now ~1.1 s instead of ~1.5 s (it hit 3.4 s once under load).
- Windows adaptations: no host `mosquitto_sub`; verified with a throwaway `eclipse-mosquitto:2.0.23` container
  (T05 owns docker-compose) and `docker exec ... mosquitto_sub`. Git Bash needs `MSYS_NO_PATHCONV=1` when passing
  absolute container paths to `docker run/exec`.
- Verify: `pytest tests/unit -k edge -q && pytest tests/contract -q` → all pass (full suite 89 passed, 11 s).
  Live: `ghdt-sim --speed 20 --duration-s 60` → 240 telemetry published, 240 received and schema-valid; a dashboard
  cmd `{"set":{"fan":1}}` gave the next state `fan=1, mode=manual, last_cmd.accepted=true`.
- Open issues: none.

## T03: Twin core: model, Kalman filter, forecast, metrics (2026-12-06)
- Decisions:
  - `ScalarKF` initialises from the first non-null measurement (x = z, P = R); before that `predict` returns None.
  - `ExogenousEstimator` trend = least-squares slope over the last 15 min (clipped ±2 °C/h); light = 5-min mean;
    `clear_sky=True` rescales that mean by a sun-path shape computed from the UTC clock (own formula, no plant import).
  - `forecast()` evaluates T_out/lux at each step's midpoint and takes `lux_offset` so T07 can remove the grow-light
    lux in the "all off" forecast. Returns 31 points `[ts, T]` including t0.
  - `MaturedForecastLedger.match` picks the closest target within ±5 s, consumes it and any older ones, drops stale
    targets, and still returns the matured value when the measurement is null (no error recorded then).
  - `params.json` also holds `step_s`, `forecast` options, controller `alarms` and `pending_timeout_s` for T07.
  - Note for the report: with P large, `P⁻ = φ²P + qΔ` can shrink between samples; that is the spec's formula.
- Verify: `pytest tests/unit -k twin -q` → 17 passed; `pytest tests/contract/test_isolation.py -q` → 1 passed.
  KF on synthetic data (σ = 0.15) gives RMSE(est, truth) < 0.15.
- Open issues: none.

## T05: Infrastructure: Docker Compose, Mosquitto, InfluxDB, Grafana, Node-RED (2026-12-06)
- Decisions:
  - Compose project name `ghdt`; `make up` = `docker compose up -d --build --wait` on the 4 core services, so it
    returns only when all are healthy (first run incl. Node-RED image build ≈ 75 s, later ≈ 30 s).
  - `docker/python.Dockerfile` uses `pip install -e .` (not `pip install .`) so `ghdt.common.schemas` still finds
    `/app/contracts/schemas`. Added a root `.dockerignore` (keeps `.venv`, `.git`, `.env`, `data` out of the build context).
  - Grafana: anonymous Viewer on; admin login stays the image default `admin/admin` (used by the integration test).
  - Mosquitto: `connection_messages false` because healthchecks connect every 5 s.
  - **Bridge template deviates from 7.2 by one line: `notifications false`.** With the default bridge notifications
    Mosquitto sets a `$SYS/...` will topic, and broker.hivemq.com drops the connection right after CONNECT. Verified:
    with the line, a cmd published locally arrives at `broker.hivemq.com`.
  - `bridge-on` renders the template with a Python one-liner (no `envsubst` on Windows); `bridge-off` deletes the file.
  - Placeholders created: `nodered/flows.json` = `[]`, `grafana/dashboards/greenhouse.json` (empty panels).
- Windows adaptations: `MSYS_NO_PATHCONV=1` for `docker exec` with absolute container paths; healthchecks run inside
  the containers so they are shell-agnostic.
- Verify: `make up && GHDT_INT=1 pytest tests/integration/test_infra.py -q && docker compose ps` → 4 passed; mosquitto,
  influxdb, grafana, nodered all `healthy`. Python app image builds and `ghdt-sim` runs inside it.
- Open issues: Node-RED `flows.json` is a single-file bind mount; if deploying from the editor fails with EBUSY on
  Windows, T09 should regenerate flows with `build_flows.py` instead of editing in the UI.
