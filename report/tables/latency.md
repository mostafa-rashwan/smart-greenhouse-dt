# Loop latency (ms)

Mode A (Python edge), local Mosquitto, sim speed 1, one observer client on the same host.

| metric | what | n | mean | p50 | p95 | max |
|---|---|---|---|---|---|---|
| L1 | telemetry received -> `twin/predict` (same seq) received | 100 | 25.6 | 39.7 | 43.8 | 46.6 |
| L2 | `cmd` published -> `state` with that id received | 100 | 27.0 | 42.0 | 47.2 | 48.6 |

Expected locally: L1 < 50 ms, L2 < 200 ms. Mode B (Wokwi via HiveMQ) is measured in T12.
