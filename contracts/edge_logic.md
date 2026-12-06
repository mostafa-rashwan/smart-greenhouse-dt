# Edge logic (contract): the single spec both edges implement

Implemented identically by the Python edge (`src/ghdt/edge/logic.py`, T02) and the ESP32 firmware
(`firmware/src/logic.*`, T04). The scenario table at the end is executable: `tests/contract/test_edge_scenarios.py`
replays every row against the Python edge, and T04 must satisfy the same rows.

## 1. Sampling and telemetry
- Sample every 5 s (sim time). Each sample builds one `telemetry` payload; `seq` starts at 0 and increments by 1.
- `ts` = the sample timestamp. All timers below (watchdog, pump run time, lockout, alarm rate limit, periodic
  state) use **sample/command timestamps (sim time)**, never the wall clock.
- `soil` (%) = `clamp((3000 − soil_raw) / (3000 − 1200) · 100, 0, 100)`, rounded to 0.1.
  (raw 3000 = 0 % dry, raw 1200 = 100 % wet.)
- `temp, hum, t_out, h_out` are passed through as read (`null` if the read failed); `soil_raw`, `lux` as read.
- `act` in telemetry and state is always the **effective** actuator state (after safety).

## 2. Modes
Each edge holds a *requested* actuator set and derives the *effective* set by applying safety (section 4).

| Mode | Who sets the requested actuators |
|---|---|
| `manual` | dashboard/cli commands only |
| `rule` | the edge's own rules (section 3), evaluated every sample |
| `twin` | twin commands; if `fallback == true`, the rules (section 3) drive instead |

Default mode at boot: `rule`, `fallback = false`, all actuators 0.

## 3. Rule logic (baseline, reactive, measured indoor T only)
Strict comparisons. Between the thresholds the previous requested value is held (hysteresis).

| Actuator | ON when | OFF when |
|---|---|---|
| fan | `temp > 30.0` | `temp < 27.0` |
| heater | `temp < 16.0` | `temp > 19.0` |
| pump | `soil < 35.0` | `soil > 60.0` (continuous; deliberately naive, the safety lockout limits it) |
| grow | hour in [06:00, 20:00) **and** `lux < 5000` → 80 | `lux > 9000` **or** hour outside [06:00, 20:00) → 0 |

- `hour` is the **UTC** hour of the sample `ts` (the simulator's clock is UTC).
- If `temp` is `null`, fan and heater requests are held (not changed). Grow has no dwell at the edge.

## 4. Safety (every sample and every command, all modes; applied in this order)
Uses the last **non-null** indoor temperature (`T_last`).

1. `T_last ≥ 35.0` → heater OFF, safety `HEATER_CUTOFF`, alarm `OVERHEAT`.
2. `T_last ≥ 38.0` → fan forced ON, safety `FAN_FORCED`.
3. 3 or more consecutive `null` indoor temperature reads → heater OFF, safety `SENSOR_FAIL_SAFE`,
   alarm `SENSOR_FAIL`. Clears on the next valid read.
4. Fan and heater both ON after steps 1 to 3 → heater OFF, safety `INTERLOCK`.
5. Pump: when the effective pump has been ON continuously for **≥ 30 s** (measured from the timestamp at which it
   turned ON), pump OFF, the *requested* pump is reset to 0, and the pump is locked out for 60 s (until
   `trip_ts + 60 000 ms`). While locked out the effective pump stays 0 and safety lists `PUMP_LOCKOUT`.
   The lockout ends at the first evaluation with `ts ≥ trip_ts + 60 000`.

`state.safety` lists the overrides active after the latest evaluation, in the order above.

## 5. Watchdog (twin mode)
- Every `twin/predict` received is a heartbeat: `last_twin_ts = predict.ts`. Switching into `twin` mode also
  sets `last_twin_ts = now`.
- At each sample in `twin` mode: if `now − last_twin_ts > 30 000 ms` → `fallback = true`, alarm `TWIN_OFFLINE`.
- The next heartbeat clears `fallback` immediately. Leaving `twin` mode clears `fallback`.

## 6. Commands (precedence)
1. Validate against `cmd.schema.json`. Invalid → rejected, reason starts with `"invalid"`, nothing changes.
2. `mode`, if present, is applied first.
3. `set` from `src = dashboard | cli`: if the command had no `mode`, mode becomes `manual`; then apply `set`.
4. `set` from `src = twin`: applied only if `mode == "twin"` and `fallback == false`, otherwise rejected with
   reason `"not in twin mode"` or `"fallback active"` (checked in that order).
5. Safety (section 4) is re-applied immediately; a `state` is published with
   `last_cmd = {id, accepted, reason}` (`reason = null` when accepted).

## 7. Alarms
| Code | Condition (at a sample) | Severity |
|---|---|---|
| `OVERHEAT` | `temp ≥ 35.0` | `crit` |
| `UNDERTEMP` | `temp ≤ 12.0` | `warn` |
| `SOIL_DRY` | `soil < 20.0` | `warn` |
| `SENSOR_FAIL` | 3 consecutive null indoor temperature reads | `crit` |
| `TWIN_OFFLINE` | watchdog trips (section 5) | `warn` |

`src = "edge"`. Rate limit: at most one alarm per code per 60 s of sim time; an alarm is re-sent every 60 s while
its condition persists.

## 8. State publishing
`state` (retained) is published when the effective actuators, mode, fallback or safety list change, after every
command, and at least every 60 s.

## 9. Scenario table (executable)

How to read a row:
- `given`: start mode (`mode=…`) and the UTC hour of t = 0 (`hour=…`). The edge is fresh: all actuators 0,
  `fallback=false`.
- `steps` are run in order, separated by `;`. `t` is seconds after t = 0 (exact, no jitter).
  - `S@t k=v …` is a sample. Defaults: `temp=22 hum=60 soil=50 lux=10000 t_out=20 h_out=60`. `soil` is given in %;
    the harness converts it to `soil_raw = 3000 − 18·soil`. `temp=null` is a failed read.
  - `C@t {json}` is a command; the harness adds `v`, `id` (`"s"+row id`) and `ts`.
  - `H@t` is a `twin/predict` heartbeat with `ts` = t.
- `act` = expected effective `fan/heater/pump/grow` after the last step.
- `safety` = expected `state.safety` after the last step (`-` = empty).
- `last_cmd`: `-` (not checked), `ok` (accepted), or `rej:<reason prefix>`.

| id | given | steps | act | mode | fallback | safety | last_cmd |
|---|---|---|---|---|---|---|---|
| E01 | mode=rule hour=12 | S@0 temp=31 | 1/0/0/0 | rule | false | - | - |
| E02 | mode=rule hour=12 | S@0 temp=31; S@5 temp=28 | 1/0/0/0 | rule | false | - | - |
| E03 | mode=rule hour=12 | S@0 temp=31; S@5 temp=26.5 | 0/0/0/0 | rule | false | - | - |
| E04 | mode=rule hour=12 | S@0 temp=15 | 0/1/0/0 | rule | false | - | - |
| E05 | mode=rule hour=12 | S@0 soil=30 | 0/0/1/0 | rule | false | - | - |
| E06 | mode=rule hour=12 | S@0 soil=30; S@10 soil=30; S@20 soil=30; S@30 soil=30 | 0/0/0/0 | rule | false | PUMP_LOCKOUT | - |
| E07 | mode=rule hour=12 | S@0 soil=30; S@10 soil=30; S@20 soil=30; S@30 soil=30; S@60 soil=30; S@95 soil=30 | 0/0/1/0 | rule | false | - | - |
| E08 | mode=rule hour=12 | C@0 {"src":"dashboard","set":{"heater":1}} | 0/1/0/0 | manual | false | - | ok |
| E09 | mode=rule hour=12 | C@0 {"src":"dashboard","set":{"heater":1}}; S@5 temp=36 | 0/0/0/0 | manual | false | HEATER_CUTOFF | ok |
| E10 | mode=manual hour=12 | S@0 temp=38.5 | 1/0/0/0 | manual | false | HEATER_CUTOFF,FAN_FORCED | - |
| E11 | mode=manual hour=12 | C@0 {"src":"dashboard","set":{"fan":1,"heater":1}} | 1/0/0/0 | manual | false | INTERLOCK | ok |
| E12 | mode=rule hour=12 | C@0 {"src":"twin","set":{"fan":1}} | 0/0/0/0 | rule | false | - | rej:not in twin mode |
| E13 | mode=twin hour=12 | H@0; C@1 {"src":"twin","set":{"fan":1}} | 1/0/0/0 | twin | false | - | ok |
| E14 | mode=twin hour=12 | H@0; S@5 temp=25; S@35 temp=31 | 1/0/0/0 | twin | true | - | - |
| E15 | mode=twin hour=12 | H@0; S@5 temp=25; S@35 temp=31; C@36 {"src":"twin","set":{"heater":1}} | 1/0/0/0 | twin | true | - | rej:fallback active |
| E16 | mode=twin hour=12 | H@0; S@5 temp=25; S@35 temp=31; H@40 | 1/0/0/0 | twin | false | - | - |
| E17 | mode=manual hour=12 | C@0 {"src":"dashboard","set":{"heater":1}}; S@5 temp=null; S@10 temp=null; S@15 temp=null | 0/0/0/0 | manual | false | SENSOR_FAIL_SAFE | ok |
| E18 | mode=rule hour=12 | C@0 {"src":"dashboard","mode":"twin"} | 0/0/0/0 | twin | false | - | ok |
| E19 | mode=rule hour=7 | S@0 lux=1000 | 0/0/0/80 | rule | false | - | - |
| E20 | mode=rule hour=12 | S@0 lux=1000; S@5 lux=12000 | 0/0/0/0 | rule | false | - | - |
| E21 | mode=rule hour=22 | S@0 lux=0 | 0/0/0/0 | rule | false | - | - |
| E22 | mode=manual hour=12 | C@0 {"src":"dashboard","set":{"fan":5}} | 0/0/0/0 | manual | false | - | rej:invalid |
| E23 | mode=twin hour=12 | H@0; C@1 {"src":"dashboard","set":{"pump":1}} | 0/0/1/0 | manual | false | - | ok |
| E24 | mode=rule hour=12 | S@0 temp=28; C@1 {"src":"cli","mode":"rule","set":{"fan":1}}; S@5 temp=28 | 1/0/0/0 | rule | false | - | - |
