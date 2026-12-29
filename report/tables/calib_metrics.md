# Twin validation metrics (°C)

Params from params.json; KF q=1e-03, r=0.09; clear-sky lux shaping: False.

| dataset | samples | rmse_1step | rmse_sim | rmse_h_5min | rmse_h_10min | rmse_h_15min | rmse_h_30min | rmse_h_45min | rmse_h_60min | bias_30min | max_err_30min | n_30min | rmse_30min_no_switch | rmse_30min_switch | rmse_30min_known_inputs | rmse_30min_live |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E5 | 17251 | 0.169 | 0.560 | 0.555 | 0.781 | 0.836 | 1.144 | 1.440 | 1.795 | 0.033 | 5.817 | 16863 | 0.510 | 2.098 | 0.514 | 0.792 |
| E6 | 17244 | 0.166 | 0.617 | 0.506 | 0.866 | 1.124 | 1.266 | 1.460 | 2.014 | 0.040 | 5.190 | 16853 | 0.499 | 2.439 | 0.540 | 1.003 |

Target: 30-min forecast RMSE < 1.0 °C on E5 and E6, judged on `rmse_30min_live` (the live twin,
whose forecast follows the active controller). `rmse_h_*` hold the actuators constant over the
horizon and are kept as a diagnostic (`*_no_switch` / `*_switch` split them by whether a
controller switched).
