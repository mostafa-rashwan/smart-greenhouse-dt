# Twin validation metrics (°C)

Params from params.json; KF q=1e-06, r=0.09; clear-sky lux shaping: False.

| dataset | samples | rmse_1step | rmse_sim | rmse_h_5min | rmse_h_10min | rmse_h_15min | rmse_h_30min | rmse_h_45min | rmse_h_60min | bias_30min | max_err_30min | n_30min | rmse_30min_no_switch | rmse_30min_switch | rmse_30min_known_inputs | rmse_30min_live |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| E5 | 17251 | 0.373 | 0.560 | 0.504 | 0.675 | 0.752 | 1.072 | 1.394 | 1.758 | 0.026 | 5.375 | 16863 | 0.487 | 1.960 | 0.487 | 0.785 |
| E6 | 17244 | 0.477 | 0.697 | 0.645 | 0.852 | 1.068 | 1.565 | 1.753 | 1.635 | 0.051 | 5.336 | 16853 | 0.586 | 3.223 | 0.748 | 1.227 |

Target: 30-min forecast RMSE < 1.0 °C on E5 and E6, judged on `rmse_30min_live` (the live twin,
whose forecast follows the active controller). `rmse_h_*` hold the actuators constant over the
horizon and are kept as a diagnostic (`*_no_switch` / `*_switch` split them by whether a
controller switched).
