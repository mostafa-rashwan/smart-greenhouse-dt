# MQTT topics and command precedence (contract, schema v1)

Prefix `P = course/{TEAM_ID}/greenhouse`. `TEAM_ID` comes from `.env` (make it unique, e.g. `gh-x7k2q`,
because mode B bridges to a public broker). Python code builds these names with `ghdt.common.topics.Topics`.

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

**The twin must never subscribe to `sim/truth`** (enforced by `tests/contract/test_isolation.py`).

All payloads carry `"v": 1` and `ts` = epoch **milliseconds** (int). `null` means "sensor read failed".
Full payload definitions: `contracts/schemas/*.schema.json`; one valid example each in `contracts/examples/`.

Notes on the schemas (decisions made in T00):
- `telemetry`, `cmd`, `state` reject unknown keys (`additionalProperties: false`); the others allow extras.
- `cmd` may carry an optional `decision` object (the twin puts `decision.reason` there, section 6.5).
- `state.last_cmd` is `null` until the edge has received its first command.
- `alarm.severity` ∈ `info | warn | crit`; `alarm.src` ∈ `edge | twin`.

## Command precedence (identical in the Python edge and the firmware)

1. **Safety** always wins (see `edge_logic.md`).
2. `cmd.mode` is applied first, if present.
3. `cmd.set` from `src=dashboard|cli` without `mode` switches mode to `manual`, then applies.
4. `cmd.set` from `src=twin` is applied **only** when `mode == "twin"` and `fallback == false`; otherwise it is
   rejected with reason `"not in twin mode"` or `"fallback active"`.
5. In `rule` mode, the edge's own hysteresis rules drive fan/heater/pump/grow each sample.
6. In `twin` mode, if no `twin/predict` arrives for 30 s (sim time), `fallback = true` and rule logic drives;
   alarm `TWIN_OFFLINE`. It clears automatically on the next `twin/predict`.
7. Every command produces a `state` publish with `last_cmd`.
