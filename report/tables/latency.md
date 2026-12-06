# Loop latency (ms)

Mode A (Python edge), local Mosquitto, sim speed 1, one observer client on the same host.

| metric | what | n | mean | p50 | p95 | max |
|---|---|---|---|---|---|---|
| L1 | telemetry received -> `twin/predict` (same seq) received | 100 | 24.0 | 39.9 | 44.2 | 45.3 |
| L2 | `cmd` published -> `state` with that id received | 100 | 27.5 | 26.1 | 52.2 | 52.6 |

Expected locally: L1 < 50 ms, L2 < 200 ms. Mode B (Wokwi via HiveMQ) is measured in T12.
