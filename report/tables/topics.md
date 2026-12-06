# MQTT topics

Copied from `contracts/topics.md` (schema v1). `P = course/{TEAM_ID}/greenhouse`; payloads are JSON with `"v": 1` and `ts` in epoch milliseconds; schemas in `contracts/schemas/`.

| Topic | Publisher → Subscriber | QoS | Retained | Rate | Schema |
|---|---|---|---|---|---|
| `P/telemetry` | edge → twin, recorder, Node-RED | 0 | no | every 5 s (sim time) | `telemetry` |
| `P/cmd` | twin, Node-RED → edge | 1 | no | on change only | `cmd` |
| `P/state` | edge → all | 1 | **yes** | on change + every 60 s | `state` |
| `P/status` | edge (LWT) → all | 1 | yes | connect / LWT | `status` |
| `P/alarm` | edge, twin → all | 1 | no | on event (rate-limited 1/min per code) | `alarm` |
| `P/twin/predict` | twin → all (edge uses it as heartbeat) | 0 | no | once per telemetry | `predict` |
| `P/twin/status` | twin (LWT) → all | 1 | yes | connect / LWT | `status` |
| `P/twin/whatif/req` | Node-RED → twin | 1 | no | on demand | `whatif_req` |
| `P/twin/whatif/res` | twin → Node-RED | 1 | no | on demand | `whatif_res` |
| `P/sim/env` | plant → Wokwi firmware (mode B only) | 0 | no | every 5 s | `sim_env` |
| `P/sim/truth` | plant → recorder only | 0 | no | every 5 s | `sim_truth` |

The twin never subscribes to `P/sim/truth` (checked by `tests/contract/test_isolation.py`).
