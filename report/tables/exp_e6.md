# Final validation E6

E6: twin mode, seed 306, 24 h, calibrated params. `rmse_30min_live` = the running twin's forecast (follows its own controller inside the horizon); `rmse_h_30min` = actuators held (diagnostic).

| dataset | samples | rmse_1step | rmse_30min_live | rmse_h_30min | rmse_30min_no_switch | rmse_30min_switch | rmse_30min_known_inputs | bias_30min | max_err_30min |
|---|---|---|---|---|---|---|---|---|---|
| E6 | 17244 | 0.48 | 1.23 | 1.56 | 0.59 | 3.22 | 0.75 | 0.05 | 5.34 |
