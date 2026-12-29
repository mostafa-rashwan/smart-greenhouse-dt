# Control comparison KPIs

Seed 777, 48 h from 2026-06-24T00:00:00Z, comfort band [18, 30] °C on the true air temperature. X1 = edge in manual with no commands (edge safety still active).

| run | deg_min_out | T_max | T_min | switches_fan_heater | switches_all | heater_on_h | fan_on_h | pump_on_min | pump_pulses | soil_below35_h | rmse_30min_twin | rmse_30min_persistence |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| X1 no control | 7856.81 | 37.82 | 15.07 | 714 | 714 | 0.00 | 0.50 | 0.00 | 0 | 40.01 | 0.83 | 1.22 |
| X2 rule (edge) | 930.52 | 29.89 | 15.97 | 62 | 778 | 1.18 | 13.49 | 5.50 | 10 | 0.00 | 0.77 | 1.10 |
| X3 twin (predictive) | 91.49 | 29.55 | 17.37 | 46 | 108 | 3.64 | 17.24 | 5.33 | 27 | 0.00 | 0.99 | 1.09 |
