# Ten unseen days

Weather and sensor seeds 501 to 510, 24 h each from 2026-07-01T00:00:00Z, never used for fitting or tuning. Both modes see the same days. Persistence predicts that the temperature in 30 min equals the one measured now.

| metric (mean, min to max) | rule mode | twin mode |
|---|---|---|
| 30-min forecast RMSE, twin (°C) | 0.73 (0.67 to 0.75) | 1.02 (0.97 to 1.16) |
| 30-min forecast RMSE, persistence (°C) | 1.07 (1.02 to 1.09) | 1.12 (1.07 to 1.17) |
| degree-minutes outside [18, 30] °C | 468.00 (437.93 to 496.70) | 58.64 (47.12 to 68.84) |
| fan + heater switches | 27.40 (20.00 to 32.00) | 22.00 (18.00 to 28.00) |
| heater on (h) | 0.55 (0.45 to 0.69) | 1.76 (1.52 to 1.99) |
| fan on (h) | 6.89 (6.59 to 7.16) | 8.61 (8.16 to 8.99) |
