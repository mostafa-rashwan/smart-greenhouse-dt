# Loop latency, mode B (Wokwi firmware via broker.hivemq.com)

Local observer -> local Mosquitto -> bridge -> HiveMQ -> Wokwi ESP32 -> back. Wall clock of one client.

| metric | what | n | mean | p50 | p95 | max |
|---|---|---|---|---|---|---|
| L2 | `cmd` published -> `state` with that id received | 10 | 2525 | 2446 | 7719 | 7719 |

Also checked: telemetry cadence 5 s +- 1 s (13 samples), firmware temp vs truth max |error| 0.37 °C (13 pairs), fan command changed the plant slope 3.50 -> -9.29 °C/h.
