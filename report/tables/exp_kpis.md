# Control comparison KPIs

Seed 777, 48 h from 2026-06-24T00:00:00Z, comfort band [18, 30] °C on the true air temperature. X1 = edge in manual with no commands (edge safety still active).

| run | deg_min_out | T_max | T_min | switches_fan_heater | switches_all | heater_on_h | fan_on_h | pump_on_min | pump_pulses | soil_below35_h | rmse_30min_twin |
|---|---|---|---|---|---|---|---|---|---|---|---|
| X1 no control | 7856.81 | 37.82 | 15.07 | 714 | 714 | 0.00 | 0.50 | 0.00 | 0 | 40.01 | 0.84 |
| X2 rule (edge) | 930.52 | 29.89 | 15.97 | 62 | 778 | 1.18 | 13.49 | 5.50 | 10 | 0.00 | 0.77 |
| X3 twin (predictive) | 108.65 | 29.55 | 17.22 | 30 | 90 | 3.93 | 17.15 | 5.50 | 26 | 0.00 | 1.29 |
