# What-if scenarios

W1/W2: the twin's what-if answer (held actuators, from its estimate at that moment) vs the measured temperature while the actuators were really forced. W3: fan failure at 12:00 in twin mode.

| scenario | start_utc | pred_end_C | baseline_end_C | meas_end_C | end_error_C | rmse_path_C | alarms |
|---|---|---|---|---|---|---|---|
| W1 fan ON 30 min | 13:00 | 28.03 | 28.03 | 29.20 | -1.17 | 0.62 | - |
| W2 heater ON 30 min | 03:00 | 19.36 | 16.14 | 21.40 | -2.04 | 1.82 | - |
| W3 fan failure at 12:00 (twin mode) | 12:00 | nan | nan | 40.63 | 7.26 | 8.25 | OVERHEATx171 |
