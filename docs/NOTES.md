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

## T06: Calibration pipeline and validation (2026-12-06)
- Decisions:
  - E1..E4 actuators are applied through `EdgeLogic` commands (manual mode) so edge safety acts as on the device;
    E5 uses `EdgeLogic` rule mode. Training CSVs in `data/calib/`, validation (E5, E6) in `data/validation/`.
    Start times: E1 06-15 00:00, E2 06-16 20:00, E3 06-17 10:00, E4 06-18 06:00, E5 06-20 00:00, E6 06-22 00:00 (UTC).
  - Output-error fit on a 30-s grid (exact ZOH, so no discretisation error), 5 starts (EE guess, 6.2 defaults,
    3 seeded random), soft-L1 with f_scale 0.5. Initial state of each run = mean of its first 3 measurements.
  - Tried and rejected (worse on E5): equal weighting per experiment (1.09 °C), fitting E2..E4 only (1.80 °C),
    segmented 30/60-min multiple-shooting fits (1.57 / 1.22 °C). Kept the plain global output-error fit.
  - KF q tuned on E4 → 1e-6 (grid edge; E4's random actuator switching makes larger q no better).
  - Perf: cached the trend slope / lux mean in `twin/forecast.py` (results unchanged); full `ghdt-calibrate all` ≈ 16 s.
- Results: τ = 5061 s, c_f = 2.82, k_h = 0.00213 °C/s, g_l = 6.2e-5, b = 1.0e-4. Steady heater gain k_h·τ = 10.76 °C
  (truth 10.8) and c_f 2.82 (truth 3.0) are recovered well; τ is long because one node must also represent the
  slow thermal mass (see `report/tables/param_recovery.md`).
- **E5 target missed by 0.07 °C: `rmse_h(30 min)` = 1.07 °C.** Allowed remedies tried: clear-sky lux shaping
  (1.09, worse), q retune (1e-5..1e-3: 1.08..1.14, worse). Diagnosis (now in the metrics table): when fan/heater
  stay unchanged over the 30-min horizon the error is 0.49 °C; in the 25 % of windows where the rule controller
  switched an actuator it is 1.96 °C, because the live forecast assumes "current actuators held". Given the
  actuators that were really applied, the same model forecasts 30 min ahead with 0.49 °C ("known inputs"), well
  under target. So the model is accurate; the miss is the forecast's input assumption under bang-bang rule control.
  E6 (twin mode) is generated/evaluated once T07 exists.
- Verify: `ghdt-calibrate all && pytest tests/unit -k "calib or recovery" -q && cat report/tables/calib_metrics.md`
  → runs in 16 s; 4 passed; metrics above. Full suite 108 passed.
- Open issues: E6 pending T07.

## T07: Twin engine, predictive controller, what-if and MQTT service (2026-12-06)
- Decisions:
  - `TwinEngine.on_telemetry` returns `(None, [], [])` for duplicates (seq seen in the last 64) or `ts <= last ts`,
    and before the first temperature; callers skip a None predict.
  - KF predict uses the previous sample's actuators, T_out and lux over the real `ts` gap (zero-order hold).
  - `t_pred_h_off` removes the grow lamp's own light: `lux_offset = -8000·grow/100` (BH1750 lamp contribution
    from the 6.1 sensor table; a device characteristic, not a fitted or truth thermal parameter). The grow-light
    decision also uses this "natural" lux, otherwise the lamp's own light would switch it off (lux > 9000).
  - Controller hour = UTC hour of the message ts (sim clock is UTC). Dwell is also restarted when the edge changes
    an actuator on its own (e.g. safety), seen as a difference from the controller's last wish.
  - Command = only the actuators that differ from the last known act (`set` holds the diff), with
    `decision = {diff..., reason}`; the latest decision is repeated in every predict (`decision`) for dashboards.
  - Known act = latest of telemetry `act` and `state.act`. Pending clears on matching `state.last_cmd.id` or 15 s.
  - Forecast alarms use `t_pred_h` (current actuators), severity `warn`, 600 s per code.
  - Service: one worker thread consumes a queue filled by MQTT callbacks. `twin/status` retained online + LWT offline
    (dev `ghdt-twin`). DEVICE_OFFLINE (crit) once per outage after 30 s wall silence; its ts = last telemetry ts + silence.
    Extra flag `--duration-s` (wall) to stop cleanly in scripts. Bad payloads are logged and ignored.
  - What-if: baseline = current act, scenario = current act overridden by `req.act`; optional constant `t_out`/`lux`
    from the request; reads a snapshot, never mutates the engine.
- Verify:
  - `pytest tests/unit -k "controller or engine" -q` -> 15 passed; full suite passes, `ruff check` clean.
  - Live (make up): `ghdt-twin --duration-s 250` + `ghdt-sim --speed 10 --duration-s 240 --mode twin --start 09:00Z`:
    480 telemetry -> 480 twin log lines; `rmse30=0.76` appears after 30 sim min; no cmd needed (T 25-26 °C, F 28.5 < 29).
  - Acceptance over a simulated day (E6 batch, twin mode, seed 306, calibrated params): T_a in [17.26, 29.26] °C
    (target [17, 30]), fan 2 + heater 10 = 12 switches (< 40). For comparison E5 rule mode: [15.98, 29.85], 28 switches.
- E6 metrics (rerun of `ghdt-calibrate all`): rmse_1step 0.48, rmse_h(30) 1.57 (no switch 0.59, switched 3.22,
  known inputs 0.75). Same cause as E5: the forecast assumes actuators held, and the twin controller switches the
  heater inside the horizon. Open: a controller-aware forecast (simulate the controller inside the horizon) would
  fix most of it; candidate for T11.

## T04: Wokwi ESP32 firmware (2026-12-06)
- Note: the firmware sources were first committed together with T06 (8f2a039) while the ESP32 toolchain was
  still downloading; this entry closes T04 after the build was verified.
- Decisions: C++ port of `EdgeLogic` (same safety order, pump lockout, watchdog/fallback, alarm and state
  rate limits, command validation and precedence); `SENSOR_SOURCE` = `SRC_HW` (Wokwi sliders) or `SRC_PLANT`
  (values from `sim/env`, mode B); `TELEMETRY_SRC "wokwi"`; PubSubClient buffer 1024, LWT on `status`;
  LEDC code branches for Arduino-ESP32 core v2/v3. `tools/pack_wokwi.py` writes `firmware/wokwi_bundle/`
  (gitignored) with TEAM_ID from `.env` and `--source hw|plant`.
- Fixes during build: GCC `-Wdangling-reference` false positives on ArduinoJson range-for over a temporary
  `JsonObject` (bound to a local first), unused `lastSimTs` marked `[[maybe_unused]]`. Build is warning-free
  in project code.
- Verify: `cd firmware && pio run` -> SUCCESS (RAM 16.4 %, Flash 80.1 %); `check_diagram.py` -> 10 pins and
  21 thresholds match; `pack_wokwi.py` -> 14 files, TEAM_ID=gh-ae4532. `wokwi-cli` not run (no WOKWI_CLI_TOKEN).
- Open (human): the 5-min manual Wokwi run with MQTT Explorer on broker.hivemq.com, and the DHT22 > 30 °C
  fan-LED check in rule mode.

## T08: Recorder (MQTT -> InfluxDB + CSV) and Grafana dashboard (2026-12-06)
- Decisions:
  - `influx.py`: continuous values always written as float (a field must never change type), actuators,
    `soil_raw` and booleans (`fallback`, `accepted`) as integers 0/1; nulls skipped; time = `ts`, ms precision.
    `team` tag only on `twin` (contract 5.7); `state` with `last_cmd: null` writes no `accepted`.
  - Routed to Influx: telemetry, twin/predict, cmd, state, alarm, sim/truth. Everything under `P/#` (also status,
    twin/status, what-if) goes to CSV: `data/runs/<UTC start>/<suffix with / -> _>.csv`, one-level flatten for
    `act`, `last_cmd`, `params`; lists (`traj`) and `decision` as JSON text.
  - Batching write API (flush 1 s). Bad payloads (non-JSON, not an object, no integer ts) are logged and counted
    under `bad`. Extra flags: `--no-csv`, `--duration-s`, `--log-level`.
  - Dashboard uid `greenhouse-dt` (the T05 placeholder used `greenhouse`): 11 panels (panel 2 = RMSE stat +
    RMSE time series with a red 1.0 threshold line). `team` = query variable from the `twin` tag values; only twin
    panels filter on it (telemetry has no team tag). Grow is shown as ON when > 0. Mode comes from the telemetry tag.
  - Local Grafana kept the old placeholder (same internal id) after the uid change and returned 500
    ("more than one provisioned dashboard"); fixed by recreating the local `ghdt_grafana-data` volume (provisioned
    state only). Anyone who ran T05 before should do the same once: `docker compose rm -sf grafana &&
    docker volume rm ghdt_grafana-data && make up`.
  - The integration test uses a random team id and deletes its points afterwards so they never reach the dashboard.
- Note for T10: sim time starts at `SIM_START` (June 2026), so with the default "last 1 h" range Grafana is empty
  unless the sim starts near the current time. For the T08 acceptance I ran `ghdt-sim --start <now UTC>`.
  Suggest T10 adds `--start now` (T02 owns `node.py`).
- Verify: `pytest tests/unit/test_recorder.py -q` -> 16 passed; `GHDT_INT=1 pytest tests/integration/test_recorder_int.py -q`
  -> 1 passed. Acceptance: sim (twin mode, start now) + twin + recorder 2 min at speed 1 -> recorder counts
  telemetry 25, twin/predict 25, state 5, cmd 1, sim/truth 25, bad 0; all 11 panels render data in the browser
  (alarms checked with one injected alarm, then deleted). `t_pred_h_for_now`/`rmse_h` appear only after 30 min.

## T09: Node-RED Dashboard 2 (2026-12-06)
- Decisions:
  - Property names were taken from the installed `@flowfuse/node-red-dashboard` 1.38.0 node definitions
    (`nodes/**/*.html` defaults inside the container), not from memory.
  - Topics: Node-RED substitutes env vars only when a property is exactly `${VAR}` (runtime `flows/util.js`), so
    `course/${TEAM_ID}/...` inside a topic would not work. The tab defines JSONata env vars
    (`T_CMD = "course/" & $env("TEAM_ID") & "/greenhouse/cmd"`, ...) and MQTT nodes use `${T_CMD}`.
    The broker is `${MQTT_HOST}:${MQTT_PORT}` from compose; `--host localhost` writes a fixed host (port 1883).
  - Ids: first 16 hex of sha1 of a readable key, so `flows.json` is deterministic (the unit test rebuilds and compares).
  - Live charts use the message arrival time (wall clock) and keep 30 min (60 min for measured vs twin), so they
    work whatever `SIM_START`/speed is; the forecast and what-if charts use the payload ms timestamps and are
    replaced on each message (no pruning).
  - Control widgets have `passthru: false`; `state` sets them without re-sending. Commands use the latest telemetry
    `ts` (sim time) or `Date.now()` before any telemetry; ids `dash-xxxxxx`, what-if ids `wi-xxxxxx`.
  - Alarms: function keeps the last 50 in flow context (newest first) -> `ui-table` (replace); `crit` -> red toast.
  - JS of function nodes is tested by running it in Node.js (host `node` v24; tests skip if missing) with small
    stand-ins for `flow`/`env`; every produced cmd / what-if request is schema-validated.
  - `test_nodered_int.py` publishes fake telemetry/state (dev `gh-int-test`) and checks no `src:"dashboard"` cmd
    appears; it then deletes those points from InfluxDB (the recorder may store them). Widget clicks: manual
    checklist in `nodered/README.md`.
- Verify: `python nodered/build_flows.py` (79 nodes) && `pytest tests/unit/test_flows.py -q` -> 8 passed &&
  `docker compose restart nodered` && `GHDT_INT=1 pytest tests/integration/test_nodered_int.py -q` -> 2 passed.
- Acceptance (in-app browser, sim twin mode at speed 1 + twin + recorder): Live gauges/charts update; Control: fan
  switch -> `dash-5475a4 accepted`, mode -> manual, fan off; mode dropdown -> twin, and after the 120-s dwell the
  twin re-sent fan ON (`tw-bde879`); Twin page shows both curves, numbers and "fan: T_off(+30m)=30.0 > 29.0";
  What-if fan ON -> 27.88 °C vs 30.25 °C baseline, answered immediately.

## Gate G1 (end of Day 1) check (2026-12-06)
- `make test` green (unit + contract; integration tests pass separately with GHDT_INT=1 and `make up`).
- Mode A live loop visible in Node-RED (all 5 pages) and Grafana (11 panels) with sim + twin + recorder.
- `params.json` calibrated (T06). E5 `rmse_h(30 min)` = 1.07 °C reported (target < 1.0 missed; cause documented
  under T06: controller switching inside the horizon; 0.49 °C when the actuators do not switch). E6 = 1.57 °C.

## T10: End-to-end integration, hardening and demo scripts (2026-12-06)
- Bug fixes outside T10's files (minimal patches):
  - `src/ghdt/edge/node.py`: commands were handled only once per 1-s sim step, so at speed 1 a command waited up
    to 1 s (mean ~0.5 s) before the edge reacted; a real ESP32 reacts in its MQTT callback. The step loop now
    waits for the step's wall deadline *while* handling incoming messages (`_handle_inbox(timeout=...)`).
    Sim time and results are unchanged (speed 0 / batch untouched).
  - `src/ghdt/edge/node.py`: `--start now` (current UTC time), so Grafana's default "last 1 h" shows live data.
  - `Makefile`: besides `demo` (owned), added `smoke` and `latency` helper targets.
- `tests/integration/test_e2e.py` uses a private team id and a private sim day (2026-01-01 11:00 UTC) and deletes
  that day from InfluxDB afterwards, so it never mixes with dashboard data. Scenario: heater ON by a dashboard
  command (-> manual), mode twin -> the twin switches it OFF (accepted); dashboard cmd -> manual, a `src:twin`
  cmd -> rejected "not in twin mode"; twin killed -> TWIN_OFFLINE + fallback, restarted -> clears; rows in
  telemetry/twin/state. Runs in ~26 s wall at speed 20.
- `latency.py` measures with one observer's wall clock (message `ts` is sim time, stamped at the end of the 1-s
  step, so it is not a wall timestamp). L1 = telemetry received -> predict (same seq) received, i.e. both MQTT hops
  plus the twin's work (an upper bound of "telemetry -> twin receive"); L2 = cmd published -> state with that id.
- `scripts/demo.sh` (make demo): make up, then recorder + twin + sim (`--start now`, SPEED=10, MODE=twin) on the
  host, logs in `data/runs/demo-*`, prints the URLs, follows the twin log. `scripts/smoke.sh` (make smoke): 60-s
  check of containers, dashboards and a 45-s live run.
- Verify: `make up` -> healthy; `make test-int` twice in a row -> 8 passed both times; `make smoke` -> SMOKE OK
  (90 telemetry, 90 predictions); `python -m ghdt.experiments.latency --n 100` -> L1 mean 24.0 / p95 44.2 /
  max 45.3 ms (< 50), L2 mean 27.5 / p95 52.2 / max 52.6 ms (< 200). L1 is bimodal (p50 39.9 > mean): Windows
  timer granularity (~15 ms) in the twin's queue wait.

## T11: Experiments, what-if scenarios, policy-aware forecast (2026-12-06)
- Batch closed loop (`experiments/closed_loop.py`): plant + EdgeLogic + TwinEngine in-process, no MQTT, same
  wiring as the live path (1-s plant step, 5-s sample, prediction ts feeds the edge watchdog, twin cmds go to
  `edge.on_command`). Seed 777, 48 h from 2026-06-24 00:00 UTC. X1 = edge `manual` with no commands (edge
  safety still active, which is why X1 shows fan switching at 37 °C).
- Cross-task change (asked by the user, to fix E5 = 1.07 °C): **policy-aware forecast**. `t_pred_h` and `traj` now
  follow the controller that is really active inside the horizon (rule hysteresis 30/27 fan, 16/19 heater with
  the interlock, for `rule` or twin-in-fallback; a deepcopy of the twin's own controller in `twin`; held actuators
  in `manual`). `t_pred_h_off` is unchanged. Files touched outside T11: `twin/forecast.py` (`forecast_policy`,
  `rule_policy`), `twin/engine.py` (`_policy`, order: off-forecast, controller, policy forecast, ledger, alarms),
  `twin/params.json` (`forecast.policy_aware`, `forecast.rule`), `calib/evaluate.py` (`live_replay`, column
  `rmse_30min_live`), `calib/cli.py` (plot uses the live replay). Contracts unchanged (same fields).
- Results: E5 live rmse_h(30) 1.07 -> **0.79 °C** (target < 1.0 met). E6 1.57 -> **1.23 °C**: the remaining error is
  first-order model error during night heater transients (known-input RMSE ~1.4 °C at night; the real air
  overshoots 17.4 -> 22 °C after a heater pulse, the model under-predicts it).
- KPIs (`report/tables/exp_kpis.md`): deg-min outside [18,30]: X1 7857, X2 931, X3 109. Fan+heater switches:
  X1 714, X2 62, X3 30. X3 uses more heater hours (3.9 vs 1.2 h) to stay inside the band at night.
- What-if (`exp_whatif.md`): W1 fan 13:00 predicted 28.0 / measured 29.2 °C (path RMSE 0.62; fan was already on
  in rule mode so baseline = scenario). W2 heater 03:00 predicted 19.4 / measured 21.4 (path RMSE 1.82, same
  heater-transient model error). W3 fan failure at 12:00: edge OVERHEAT x171, no FORECAST_OVERHEAT, twin live
  rmse_h rises 1.0 -> 8.3 °C (acceptance "or rising rmse_h" met). Why no forecast alarm: q = 1e-6 makes the KF
  trust the model, which still assumes a working fan, so t_est lags 5 °C below truth. Innovation-based fault
  detection (residual > 3 sigma for N samples -> FAULT alarm) is future work.
- `data/experiments/*.csv` (12 MB) are regenerated by `make experiments`; added to `.gitignore`, not committed.
- Verify: `ghdt-experiments all` -> 90.8 s (< 5 min), 6 figures `report/figures/exp_*.png`, 3 tables;
  `pytest tests/unit/test_experiments.py` -> 5 passed; full `make test` green; `ruff check` clean.

## T13: Report engineering assets (2026-12-06)
- `report/schematic/schematic.py` (schemdraw 0.23) draws the reference schematic with **net labels** instead of
  long wires (standard practice, readable at A4). Pins are parsed from `firmware/src/config.h`, so the drawing
  follows the firmware. It also calls `report/schematic/tables.py`, which writes the four tables.
- `wiring.md` reuses `firmware/tools/check_diagram.py` (imported by path) and stops with an error if a config.h
  pin is not wired to the same ESP32 pin in `diagram.json`: wiring table == firmware pins by construction.
- `bom.md`: the old plan's per-item price list is not in the repo (only "~500 EGP for ESP32 + DHT22 + wires"), so
  prices are approximate Egyptian retail estimates, consistent with that figure, clearly labelled "reference
  cost; not purchased; not re-verified". Total about 2135 EGP.
- `power_budget.md`: datasheet typical values with a source column; worst case 3.87 A at 12 V (46 W) ->
  12 V / 5 A adapter, 5 V buck >= 2 A. Not measured (nothing built).
- Mermaid: `report/diagrams/{architecture,dataflow,firmware_flowchart,sequence_cmd}.mmd`, rendered by
  `report/diagrams/render.sh` with `npx @mermaid-js/mermaid-cli@12.2.0`, pointing puppeteer at the installed
  Chrome/Edge (`PUPPETEER_SKIP_DOWNLOAD=1`) so no Chromium download. First run ~2.5 min (npx install), then ~1 min.
- Lint: `report/` is outside `make lint` (src tests); both scripts are still `ruff check` clean (file-level
  `noqa: E501` for long markdown strings).
- Verify: `python report/schematic/schematic.py && ls report/figures report/tables` -> schematic.svg/png,
  architecture/dataflow/firmware_flowchart/sequence_cmd .svg/.png, bom/wiring/power_budget/topics .md all present.

## T14: Report draft, slides outline, video script, defence Q&A (2026-12-06)
- Chapters `report/chapters/00_abstract.md` to `08_conclusion.md` + `appendices.md` (IEEE reference list and
  appendices A to F). Every number carries an HTML comment naming its `report/tables/*.md` source; the only
  number not from a table is the test count (160 collected, 8 integration), taken from `pytest --collect-only`.
- References: 20 candidates (2019+, plus Mosquitto 2017 as a tool citation) found by web search on 2026-12-06,
  all marked **UNVERIFIED**. Titles/authors that the search did not confirm are written as "[title to verify]" or
  "[authors to complete]" instead of guessed.
- Honest reporting: E6 live RMSE 1.227 °C is stated as a missed target with its cause; W3 shows no automatic
  fault alarm. The section-4 limitations paragraph is in chapter 7.
- AI-use declaration drafted in chapter 6.1 (to adapt to the course policy).
- Remaining `[[TODO]]` (12) are human items only: Wokwi run and latency (T12), dashboard and Wokwi screenshots,
  instructor confirmation, course AI policy, contribution table. No TODO hides a missing number
  from our own runs except the T12 Wokwi latency.
- Verify: `grep -c "UNVERIFIED" report/references_candidates.md` -> 26; `grep -rn "TODO" report/chapters | wc -l`
  -> 12 (all human/T12 items listed above).

## T15: README, runbook, release check (2026-12-06)
- `README.md` rewritten (what it is, architecture figure, 5-command quick start, modes A to D, results table from
  `report/tables`, repo map, credits, AI-use statement). `docs/RUNBOOK.md`: day-before and 15-minute
  checklists, demo order, troubleshooting table (Docker down, busy ports, blank Node-RED, Grafana no data or
  duplicate provisioning, twin offline, HiveMQ unreachable -> mode A only, Wokwi Wi-Fi).
- `make release-check`: `make lint test`, `make up`, `make test-int`, `ghdt-calibrate evaluate`,
  `ghdt-experiments control --hours 2 --out data/runs/release-check`, `check_diagram.py`, `pio run`.
- Cross-task edits (small, needed by the release check): `src/ghdt/experiments/cli.py` gained `--hours` and
  `--out DIR` (the spec's `control --hours 2` did not exist, and a 2-h run must not overwrite the report's
  48-h tables); Makefile `figures` target now runs the schematic/tables generator and the Mermaid render
  instead of printing TODO.
- `ghdt-calibrate evaluate` regenerates `report/tables/calib_metrics.*` deterministically (no diff after the run).
- Verify: `make release-check` -> lint clean, unit+contract green, 4 containers healthy, integration 8 passed,
  E5 live 0.785 / E6 live 1.227 °C, 2-h control run in 1.9 s, 10 pins + 21 thresholds match, firmware
  `[SUCCESS]` (RAM 16.4 %, Flash 80.1 %), `RELEASE CHECK OK`. Fresh-clone check not run (same machine).

## T12: Wokwi software-in-the-loop (prepared, human run pending) (2026-12-06)
- Agent part done: `scripts/wokwi_sil.sh` (TEAM_ID check, make up, bridge-on, bundle with `--source plant`,
  sim `--edge external --speed 1` + twin + recorder, instructions, bridge-off on Ctrl-C),
  `tests/integration/test_wokwi_sil.py` (skipped unless GHDT_INT=1 GHDT_WOKWI=1: cadence 5 s +- 1 s, firmware
  temp vs `sim/truth.T_a` within 1 °C, fan cmd -> state + plant slope change, L2 latency x10 via HiveMQ ->
  `report/tables/latency_wokwi.md`, then back to rule mode), `firmware/SIL.md` (steps, screenshots, parity table).
- Choice: the test matches telemetry to truth by sim `ts` (exact, else nearest within 2.5 s), because the
  firmware stamps telemetry with the `sim/env` ts it read.
- Not yet verified: needs the human Wokwi run. Open: screenshots `report/figures/wokwi_*.png`, parity table.

## Change (2026-12-06): no demo video
- Rashwan does not want a video. Removed `report/video_script.md`, the appendix "Demo video" section and its
  TODO, and the video mentions in README and RUNBOOK. The live demo order stays in RUNBOOK. The T14 entry above
  still names the script as originally delivered; it no longer exists.

## T12: Wokwi SIL run (2026-12-06)
- `GHDT_INT=1 GHDT_WOKWI=1 pytest tests/integration/test_wokwi_sil.py -q` → 1 passed.
- Cadence 5 s ± 1 s (13 samples), firmware T vs truth max 0.37 °C, fan slope +3.50 → −9.29 °C/h,
  L2 via HiveMQ mean 2525 ms / p50 2446 / max 7719 ms (n=10) → `report/tables/latency_wokwi.md`.
- First attempt failed (3 telemetry messages): the Wokwi tab was in the background and Chrome throttled the
  simulation. Fix: keep Wokwi in its own visible window (added to SIL.md troubleshooting). Firmware unchanged.
- Open: the 4 Wokwi screenshots; parity rows 4 to 6 are checked by hand during the demo.
- Change: Rashwan watched the Wokwi run live and does not want the Wokwi screenshots; their TODOs were removed
  from chapters 4 and 7 and from SIL.md.

## Study PDFs (2026-12-06)
- `docs/pdf/` holds three PDFs for Rashwan: `Project_Guide_AR.pdf` (what the project is, how to run it, every Node-RED page and Grafana panel, Egyptian Arabic),
  `Code_Explained_EN_AR.pdf` (every module, English with Arabic under it, linked to the instructor's Sections 1 to 9 and the Models.pdf exam style) and
  `Hardware_Explained_EN_AR.pdf` (every part, pin and wire, the hardware code, power and cost).
- Built with `python docs/pdf/guide.py|coding.py|hardware.py` (HTML printed by headless Chrome, so Arabic is shaped correctly). Images in `docs/pdf/img/`.
- Sections 7 to 9 are MATLAB image processing and are not part of this project; the PDFs say so. Only a comment in `firmware/src/display.cpp` changed (word "video" removed).

## Review and fixes (2026-12-29)
Before any change the original code was run in a separate clone: unit and contract tests passed, and `make calibrate` and
`make experiments` gave exactly the committed tables. The problems below were then shown on that code and fixed.

- **Kalman filter.** With `q = 1e-6` the estimate was further from the true air temperature (0.39 °C on E5, 0.49 on E6)
  than the raw sensor (0.25). `q` had been picked for the best 30-min forecast on E4. It is now the maximum-likelihood
  value of the one-step innovations on E1 to E4, `1e-3`; the estimate error is about 0.21 °C on both. The truth was only
  used to check this, not to choose `q`.
  - Better: E6 live 30-min RMSE 1.227 to 1.003, 1-step RMSE 0.373 / 0.477 to 0.169 / 0.166, degree-minutes 109 to 91,
    W3 now raises a forecast alarm.
  - Worse: E5 live 30-min RMSE 0.785 to 0.792, fan and heater switches 30 to 46, W2 path RMSE 1.82 to 2.20 °C.
- **Restart.** After a simulator or device restart the twin ignored every sample, because sequence numbers and time
  started again. A clock jump back of more than 60 s now resets the twin. Checked live: 150 of 150 samples answered.
- **Firmware.** The MQTT buffer (1024 bytes) was smaller than a `twin/predict` message (about 1080, up to 1301 bytes with
  the topic), and PubSubClient drops messages that do not fit, so the firmware would miss the twin's heartbeat. It is now
  2048, with a contract test. Compiled, but not run again in Wokwi or on a board.
- **Input checks.** The twin validates telemetry and what-if requests; one NaN used to break the estimate for good.
- **Recorder.** `state.csv` lost the command acknowledgements, and a topic with a character that Windows does not allow in
  file names stopped the recorder. Unknown topics are now counted and ignored.
- **What-if.** The grow light had no effect on the answer. It does now.
- **Dashboard.** Shows waiting, live, stale and missing-sensor states, the time of the last reading and that the data is
  simulated. Chart colours were changed because the old green and orange are hard to tell apart for colour-blind readers.
- **Docker ports** listen on 127.0.0.1 only (`BIND_ADDR` in `.env` changes it).
- **New check:** `ghdt-experiments seeds` runs ten unseen days and compares the forecast with "no change".
- E5 had been looked at when choosing between fits, so it is not a strictly unseen day; seeds 501 to 510 are.

Open, not changed because they need a contract change:
- CONTRACT-CHANGE REQUEST: the `FAN_FORCED` safety rule at 38 °C has no hysteresis, so with no other control the fan
  switched 714 times in 48 h (X1). A real relay would wear out. Suggested: release at 36 °C.
- CONTRACT-CHANGE REQUEST: `HORIZON_S` in `.env` is read but nothing uses it; the horizon comes from `params.json`.

Verify: unit + contract 170 passed; integration 8 passed, 1 skipped (Wokwi); `make lint` clean; `pio run` SUCCESS.

## Study material removed (2026-12-29)
- `docs/pdf/`, `report/qa.md` and `report/slides_outline.md` were exam preparation, so they are no longer in the
  repository. Earlier entries that name them describe that time.

## Browser demo (2026-12-29)
- `demo/` is a static page that runs `ghdt.plant`, `ghdt.edge` and `ghdt.twin` in the browser with Pyodide 314.0.8 (a fixed
  version from jsDelivr). `demo/files.json` lists the source files it loads, so there is no second copy of the code and no
  build step. `.nojekyll` is needed on GitHub Pages, which otherwise skips `__init__.py`.
- No MQTT: `demo/session.py` connects the parts directly, in the same order as `experiments/closed_loop.py`. A test checks
  that both give the same measured and estimated temperatures, and another that the file list is complete.
- Same seed (777) as the control comparison; the start is 24 June 2026, 06:00 UTC. `make lint` now covers `demo` too.
