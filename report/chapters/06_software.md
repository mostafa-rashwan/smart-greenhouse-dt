# 6 Software and Codes

Repository: <https://github.com/mostafa-rashwan/smart-greenhouse-dt> (public).
Python 3.12 package `ghdt`, ESP32 firmware in C++ (PlatformIO / Wokwi), Docker Compose for the services.

## 6.1 Development method and AI-use declaration

The work was split into 16 tasks (T00 to T15) with written contracts (MQTT topics, JSON schemas, the edge-logic
specification, the InfluxDB schema) frozen in the first task, so that each component could be built and tested
on its own. **All code was written by an AI coding assistant (Claude Code), one task per session**, from a
specification written by the team; the team defined the requirements and contracts, reviewed the code, ran the
verification commands and owns the design decisions recorded in `docs/NOTES.md`. Every module starts with a
plain-English header explaining what it does and why. [[TODO: check the course policy on AI use and adapt this
paragraph; name who reviewed which part in the appendix contribution table]].

Quality gates: `ruff` lint, type hints, unit tests without network and with fixed seeds, contract tests that
replay the edge-logic scenario table, and integration tests against the running services. The suite collects
179 tests, of which 9 integration tests need the Docker services (one of them also needs the firmware running in
Wokwi) <!-- src: pytest --collect-only, 2026-12-29 -->.

## 6.2 Repository map

| Path | Content |
|---|---|
| `contracts/` | topics, JSON schemas, edge-logic spec, InfluxDB schema (read-only after T00) |
| `src/ghdt/plant/` | truth plant: physics, weather, sensors (hidden from the twin) |
| `src/ghdt/edge/` | Python virtual ESP32: logic (spec) and MQTT node |
| `src/ghdt/twin/` | model, Kalman filter, forecast, metrics, controller, what-if, engine, MQTT service, `params.json` |
| `src/ghdt/calib/` | dataset generation, fitting, evaluation, plots |
| `src/ghdt/recorder/` | MQTT → InfluxDB and CSV |
| `src/ghdt/experiments/` | batch closed loop, KPIs, scenarios, latency |
| `firmware/` | ESP32 firmware, Wokwi `diagram.json`, pin/threshold checker |
| `nodered/`, `grafana/`, `docker-compose.yml` | dashboards and services |
| `report/` | figures, tables, schematic and diagram generators, this report |

## 6.3 Firmware

![Firmware flowchart](../figures/firmware_flowchart.png)

*Figure 6.1: firmware flowchart (source `report/diagrams/firmware_flowchart.mmd`).*

The firmware is non-blocking: `loop()` keeps Wi-Fi and MQTT alive, samples every 5 s using `millis()`, and
checks once a second whether a periodic `state` is due. Incoming messages are dispatched by topic in a callback.
`SENSOR_SOURCE` selects real sensors (`SRC_HW`, modes C and a physical build) or values from the simulated
plant (`SRC_PLANT`, mode B). The logic in `logic.cpp` is a line-by-line port of the Python edge; the specification's
scenario table is replayed automatically against the Python edge, and the firmware is checked by compilation,
by the pin/threshold checker and by the live Wokwi run. All pins and thresholds live in `config.h`, and `tools/check_diagram.py` fails if the
Wokwi wiring or the contract thresholds drift from it.

## 6.4 Key listings explained

**Exact model step** (`src/ghdt/twin/model.py`):

```python
def step_zoh(t, dt, u_fan, u_heater, t_out, lux, p):
    """Exact solution over `dt` seconds with inputs held constant (zero-order hold)."""
    a = exchange_rate(u_fan, p)                      # (1 + c_f*u_fan) / tau
    t_eq = equilibrium(u_fan, u_heater, t_out, lux, p)
    return t_eq + (t - t_eq) * math.exp(-a * dt)
```

The temperature relaxes exponentially toward the equilibrium it would reach with the current inputs. Because
the solution is exact, a 5-s step, a 60-s forecast step or a 2-minute gap are all handled by the same line.

**Kalman predict** (`src/ghdt/twin/kf.py`):

```python
self.x = step_zoh(self.x, dt, u_fan, u_heater, t_out, lux, self.p)
phi = math.exp(-exchange_rate(u_fan, self.p) * dt)
self.P = phi * phi * self.P + self.q * dt
if dt > GAP_S:
    self.P = 1.0            # long gap: stop trusting the old estimate
```

The variance shrinks with the model's own decay (`φ²`) and grows with process noise `q·Δ`; the update then
blends prediction and measurement with gain `K = P/(P + R)`.

**Predictive controller, fan rule** (`src/ghdt/twin/controller.py`):

```python
if not cur["fan"] and (f_off > fc["on_f"] or t_est > fc["on_t"]):
    if self._dwell_ok("fan", now_ms, fc["dwell_s"]):
        want["fan"] = 1
        reasons["fan"] = f"T_off(+30m)={f_off:.1f} > {fc['on_f']}"
```

`f_off` is the temperature forecast 30 minutes ahead with everything off. If it will exceed 29 °C the fan
starts now, before the air reaches 30 °C. A 120-s minimum dwell prevents chattering, the heater is never on
with the fan, and every command carries the reason shown on the dashboard. Thresholds come from
`params.json`, not code.

**Edge command precedence** (`src/ghdt/edge/logic.py`, same in `firmware/src/logic.cpp`): a twin command is
applied only in twin mode without fallback; otherwise the state reports `accepted: false` with the reason
`"not in twin mode"` or `"fallback active"`.

## 6.5 Dashboards

- **Node-RED Dashboard 2** (`/dashboard`, five pages): live values and gauges, actuator switches and mode
  selector (dashboard commands switch to manual), twin page (estimate, forecast, RMSE, last decision with its
  reason), what-if form (choose actuators and horizon, see the predicted curve), alarms.
- **Grafana** (`greenhouse-dt`, 11 panels): measured vs estimated vs forecast-for-now, RMSE over time,
  actuators, soil and light, alarms, per-team variable.

[[TODO: screenshot Node-RED twin page → report/figures/nodered_twin.png]]

[[TODO: screenshot Grafana dashboard → report/figures/grafana_dashboard.png]]

## 6.6 Database schema

InfluxDB 2.10, organisation `course`, bucket `greenhouse`; point time = message `ts` (ms).

| Measurement | Tags | Fields |
|---|---|---|
| `telemetry` | `dev`, `src`, `mode` | temp, hum, soil, soil_raw, lux, t_out, h_out, fan, heater, pump, grow, fallback |
| `twin` | `team` | t_meas, t_est, t_pred_1step, t_pred_h, t_pred_h_off, t_pred_h_for_now, rmse_1step, rmse_h |
| `command` | `src` | id, payload |
| `state` | `mode` | fan, heater, pump, grow, fallback, accepted |
| `alarm` | `code`, `severity`, `src` | value, msg |
| `truth` | n/a | T_a, T_m, rh, soil, S, T_out (simulation only, for evaluation) |

A CSV copy of every run is kept in `data/runs/` and is what calibration reads.
