# What-if scenarios

W1/W2: the twin's what-if answer (held actuators, from its estimate at that moment) vs the measured temperature while the actuators were really forced. W3: fan failure at 12:00 in twin mode.

| scenario | start_utc | pred_end_C | baseline_end_C | meas_end_C | end_error_C | rmse_path_C | alarms |
|---|---|---|---|---|---|---|---|
| W1 fan ON 30 min | 13:00 | 28.05 | 28.05 | 29.20 | -1.15 | 0.59 | - |
| W2 heater ON 30 min | 03:00 | 19.00 | 15.78 | 21.40 | -2.40 | 2.20 | - |
| W3 fan failure at 12:00 (twin mode) | 12:00 | nan | nan | 40.63 | 6.40 | 7.24 | FORECAST_OVERHEATx11 OVERHEATx171 |
