# InfluxDB schema (contract)

InfluxDB 2.x, org `course`, bucket `greenhouse`. Written only by the recorder (T08).

| Measurement | Tags | Fields | Source topic |
|---|---|---|---|
| `telemetry` | `dev`, `src`, `mode` | `temp,hum,soil,soil_raw,lux,t_out,h_out,fan,heater,pump,grow,fallback` | `telemetry` |
| `twin` | `team` | `t_meas,t_est,t_pred_1step,t_pred_h,t_pred_h_off,t_pred_h_for_now,rmse_1step,rmse_h` | `twin/predict` |
| `command` | `src` | `id`, `payload` (string, the raw JSON) | `cmd` |
| `state` | `mode` | `fan,heater,pump,grow,fallback,accepted` | `state` |
| `alarm` | `code`, `severity`, `src` | `value`, `msg` | `alarm` |
| `truth` | n/a | `T_a,T_m,rh,soil,S,T_out` | `sim/truth` |

Rules:
- Point time = message `ts`, write precision **ms**.
- `null` fields are skipped (never written as 0).
- Actuators `fan,heater,pump` and booleans `fallback,accepted` are written as integers 0/1 so Grafana can plot them.
- `grow` is an integer 0..100.
