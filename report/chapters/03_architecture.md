# 3 Digital-Twin Architecture

## 3.1 Five layers

![Five-layer architecture](../figures/architecture.png)

*Figure 3.1: the five layers (source `report/diagrams/architecture.mmd`).*

| Layer | Implementation |
|---|---|
| 1 Physical | `ghdt.plant`: 2-node thermal model (air + thermal mass), humidity, soil moisture, weather (diurnal sun, clouds, outdoor temperature) and sensor models (DHT22 x2, capacitive soil ADC, BH1750). Hidden from the twin. |
| 2 Edge | One specification (`contracts/edge_logic.md`), two implementations: the Python virtual ESP32 `ghdt.edge`, and C++ firmware for a real ESP32 running in Wokwi. 5-s sampling, modes, local safety, watchdog. |
| 3 Communication | MQTT 3.1.1 on a local Mosquitto broker; JSON schema v1; retained `state`, last-will `status`; optional bridge to the public HiveMQ broker for Wokwi. |
| 4 Model | `ghdt.twin`: first-order model, Kalman filter, 30-min forecast, matured-forecast RMSE, predictive controller, what-if. `ghdt.calib`: least-squares identification. |
| 5 Application | Recorder to InfluxDB 2.10 and CSV; Grafana dashboard (measured vs predicted, RMSE, history); Node-RED Dashboard 2 (live view, manual control, mode switch, what-if). |

Run modes: **A** Python live (default demo), **B** Wokwi software-in-the-loop (real firmware reads the
simulated plant through MQTT), **C** Wokwi standalone (sliders), **D** batch, faster than real time, for
calibration and experiments.

## 3.2 Data flow

![Data flow](../figures/dataflow.png)

*Figure 3.2: one 5-s cycle (source `report/diagrams/dataflow.mmd`).*

1. The plant integrates its equations every 1 s; every 5 s the edge reads the sensors.
2. The edge applies its rules and safety, then publishes `telemetry` (temperature, humidity, soil, light,
   outdoor values, actuator states, mode, fallback flag, sequence number).
3. The twin runs one Kalman update, a 30-minute forecast and, in twin mode, the controller; it publishes
   `twin/predict` (which is also the edge's heartbeat) and, only when a decision changes, a `cmd` with a reason.
4. The edge applies the command according to the precedence rules and publishes `state` (retained).
5. The recorder writes every message to InfluxDB; Grafana and Node-RED read them.

## 3.3 MQTT topic hierarchy

All topics share the prefix `P = course/{TEAM_ID}/greenhouse`; a unique `TEAM_ID` avoids collisions on the
public broker. <!-- src: report/tables/topics.md -->

| Topic | Publisher → Subscriber | QoS | Retained | Rate |
|---|---|---|---|---|
| `P/telemetry` | edge → twin, recorder, Node-RED | 0 | no | every 5 s |
| `P/cmd` | twin, Node-RED → edge | 1 | no | on change only |
| `P/state` | edge → all | 1 | yes | on change + every 60 s |
| `P/status` | edge (LWT) → all | 1 | yes | connect / LWT |
| `P/alarm` | edge, twin → all | 1 | no | on event, 1/min per code |
| `P/twin/predict` | twin → all | 0 | no | once per telemetry |
| `P/twin/status` | twin (LWT) → all | 1 | yes | connect / LWT |
| `P/twin/whatif/req`, `/res` | Node-RED ↔ twin | 1 | no | on demand |
| `P/sim/env` | plant → Wokwi firmware (mode B) | 0 | no | every 5 s |
| `P/sim/truth` | plant → recorder only | 0 | no | every 5 s |

Telemetry uses QoS 0 because a lost sample is replaced 5 s later and the Kalman filter tolerates gaps;
commands and state use QoS 1 because a lost command would leave an actuator in the wrong state. The twin never
subscribes to `sim/truth`; a contract test enforces it.

## 3.4 Synchronisation strategy

- **Sampling rate:** 5 s. The fitted envelope time constant is about 5000 s <!-- src: report/tables/calib_params.md -->,
  so 5 s is three orders of magnitude faster than the dynamics, while keeping message volume small (17 280
  samples per day).
- **Time base:** every payload carries `ts` in epoch milliseconds, stamped by the edge. The twin uses message
  time only, never its own clock, so it behaves identically at real time, at 20x time-lapse and in batch mode,
  and it handles irregular sampling through exact discretisation (Chapter 5).
- **Latency:** telemetry-to-prediction 24.0 ms mean, 44.2 ms p95; command-to-state 27.5 ms mean, 52.2 ms p95
  on the local broker <!-- src: report/tables/latency.md -->. Over the public broker (mode B):
  command-to-state 2525 ms mean, 7719 ms max over
  10 commands <!-- src: report/tables/latency_wokwi.md -->, still within one sample period on average.
- **Liveness:** the twin's prediction acts as a heartbeat. If none arrives for 30 s in twin mode, the edge
  switches to its own rules (`fallback`) and raises `TWIN_OFFLINE`; it returns automatically on the next
  prediction. Both edge and twin publish retained `status` with an MQTT last will.

## 3.5 Command precedence

1. Safety always wins. 2. A `mode` field is applied first. 3. `set` from the dashboard or CLI without `mode`
switches to `manual`, then applies. 4. `set` from the twin is applied only in `twin` mode without fallback,
otherwise it is rejected with a reason. 5. In `rule` mode the edge's hysteresis drives the actuators. Every
command produces a `state` with `last_cmd` (accepted or rejected, and why).

![Command sequence](../figures/sequence_cmd.png)

*Figure 3.3: a twin command round trip and the watchdog fallback (source `report/diagrams/sequence_cmd.mmd`).*
