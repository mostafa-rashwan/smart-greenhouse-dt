# Software-in-the-loop with Wokwi (mode B): step by step

Goal: the **real ESP32 firmware**, running in the Wokwi browser simulator, reads the virtual greenhouse and is
controlled by the twin, all through MQTT. About 20 minutes of a human at the browser.

```
ghdt-sim --edge external --> sim/env --> Mosquitto --bridge--> broker.hivemq.com --> Wokwi ESP32 (SRC_PLANT)
Wokwi ESP32 --> telemetry/state/alarm --> HiveMQ --bridge--> Mosquitto --> twin, recorder, Node-RED, Grafana
twin / Node-RED --> cmd --> Mosquitto --bridge--> HiveMQ --> Wokwi ESP32
```

## Before you start

- `.env` has a unique `TEAM_ID` (not `gh-change-me`); the public broker is shared by everyone.
- Docker Desktop running; a free wokwi.com account, logged in.
- The room's network allows outgoing TCP 1883 (HiveMQ). If not, skip to "If HiveMQ is blocked".

## Steps

1. In Git Bash at the repo root: `bash scripts/wokwi_sil.sh`. It starts the containers, the bridge, the sim
   (plant only, speed 1), the twin and the recorder, and packs `firmware/wokwi_bundle/` with
   `SENSOR_SOURCE=SRC_PLANT` and your `TEAM_ID`. Leave it running.
2. On wokwi.com: **New project → ESP32 → Arduino**. Replace `sketch.ino` and `diagram.json` with the bundle's
   files; add every other `.h`/`.cpp` file with "+"; paste `libraries.txt` into the Library Manager's
   `libraries.txt`. Save the project (so you can reopen it on defence day).
3. Press **Start**. Serial monitor: `source PLANT`, `WiFi OK`, `MQTT connected`, then `tel seq=... T=...` every
   5 s. The OLED shows temperature, soil, light and actuator flags.
4. Node-RED (<http://localhost:1880/dashboard>): the live page now shows `src: wokwi` values. Switch the mode to
   **twin**; within a minute the twin may send a command (for example the fan at midday). The fan LED in Wokwi
   follows, and the twin page shows the decision reason.
5. In a second terminal run the check (takes about 3 minutes, sends fan commands):
   `GHDT_INT=1 GHDT_WOKWI=1 .venv/Scripts/python -m pytest tests/integration/test_wokwi_sil.py -q`
   It writes `report/tables/latency_wokwi.md`.
6. Take the screenshots below, then Ctrl-C the script (it removes the bridge) and stop Wokwi.

## Screenshots to save (`report/figures/`)

| File | What it must show |
|---|---|
| `wokwi_circuit.png` | Wokwi circuit running, fan LED on, OLED readable |
| `wokwi_serial.png` | serial monitor with `source PLANT`, `MQTT connected`, several `tel seq=` lines and a `cmd ... accepted=1` |
| `wokwi_nodered_twin.png` | Node-RED twin page with `src: wokwi` data and a decision reason |
| `wokwi_grafana.png` | Grafana measured vs predicted panel during the Wokwi run |

## Parity statement

The firmware implements `contracts/edge_logic.md` like the Python edge. The scenario table is replayed
automatically against the Python edge (`tests/contract/test_edge_scenarios.py`); live in Wokwi we check:

| Scenario | How | Result |
|---|---|---|
| 5-s telemetry cadence, schema-valid payloads | SIL test step 1; recorder accepts them | Pass: 13 samples, 5 s ± 1 s (2026-12-06) |
| Sensors from the plant (`SRC_PLANT`) track the truth within 1 °C | SIL test step 2 | Pass: max error 0.37 °C over 13 pairs |
| Dashboard/CLI `set` → manual mode, state with `last_cmd` | SIL test step 3 | Pass: fan on, slope +3.50 → −9.29 °C/h; L2 mean 2525 ms (n=10) |
| Twin command applied only in twin mode | Node-RED: mode twin, watch a twin command accepted | To check by hand during the demo |
| Watchdog: twin stopped → `TWIN_OFFLINE`, fallback within 30 s | Ctrl-C the twin (or kill it in Task Manager), watch alarms; restart with `make twin` | To check by hand during the demo |
| Rule mode (mode C): DHT22 slider > 30 °C → fan LED on; > 35 °C → heater cut-off + `OVERHEAT` | `pack_wokwi.py` (hw) and drag the slider | To check by hand during the demo |

## If HiveMQ is blocked

Mode B is not possible on that network. Use mode C (standalone Wokwi, sliders; `python firmware/tools/pack_wokwi.py`)
to show the firmware and mode A (`make demo`) to show the twin, and say so in the report.

## Troubleshooting

- No `tel seq=` lines but `MQTT connected`: no `sim/env` arriving. Check the script is running and `make bridge-on`
  succeeded (`docker compose logs mosquitto | grep hivemq`).
- Twin sees nothing: TEAM_ID in the bundle differs from `.env`; re-run `pack_wokwi.py --source plant` and re-paste
  `config.h`.
- Wokwi "WiFi connecting" for long: reload the page.
- Telemetry stops after a few lines, `MQTT connected` repeats: the Wokwi tab is in the background and Chrome
  throttles it. Keep Wokwi in its own visible window during the run.
