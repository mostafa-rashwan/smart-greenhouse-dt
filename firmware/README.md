# ESP32 greenhouse edge firmware

Same behaviour as the Python edge (`src/ghdt/edge/logic.py`): both implement `contracts/edge_logic.md`.

| Function | GPIO | Wokwi part |
|---|---|---|
| DHT22 indoor | 4 | `wokwi-dht22` (`dht_in`) |
| DHT22 outdoor | 13 | `wokwi-dht22` (`dht_out`) |
| Soil raw ADC | 34 | `wokwi-potentiometer` (`soil`) |
| Light ADC | 35 | `wokwi-photoresistor-sensor` AO (`ldr`) |
| Fan relay | 26 | `wokwi-relay-module` + blue LED |
| Pump relay | 27 | `wokwi-relay-module` + cyan LED |
| Heater relay | 25 | `wokwi-relay-module` + red LED |
| Grow light PWM | 32 | white LED + 220 Ω |
| OLED SDA / SCL | 21 / 22 | `board-ssd1306` (0x3C) |

Files (flat, so they paste into the Wokwi web editor): `sketch.ino` (setup/loop), `config.h` (pins, thresholds,
network, `SENSOR_SOURCE`), `logic.*` (the edge brain), `sensors.*`, `actuators.*`, `net.*` (Wi-Fi, NTP, MQTT),
`display.*` (OLED).

## Build locally

```bash
cd firmware
pio run                        # first run downloads the ESP32 toolchain (slow, once)
python tools/check_diagram.py  # pins in config.h == diagram.json, thresholds == contracts/edge_logic.md
python tools/pack_wokwi.py     # -> firmware/wokwi_bundle/ (TEAM_ID taken from ../.env)
```

## Run on wokwi.com (about 5 minutes)

1. `python tools/pack_wokwi.py` (mode C, the Wokwi sensors) or `python tools/pack_wokwi.py --source plant`
   (mode B, the Python plant drives the sensors through `sim/env`).
2. On wokwi.com: **New project → ESP32 → Arduino**. Replace `sketch.ino` and `diagram.json` with the bundle's
   files, add every other `.h`/`.cpp` file (the "+" / "New file" button) and paste `libraries.txt` into the
   Library Manager's `libraries.txt`.
3. Press **Start**. Expected serial output:
   ```
   Greenhouse edge fw 1.0.0 team gh-xxxxxx source HW
   WiFi OK 10.10.0.2
   NTP OK
   MQTT connected
   tel seq=0 T=24.0 soil=50.0 lux=... act=000/0 mode=rule
   ```
4. Watch the topics with MQTT Explorer connected to `broker.hivemq.com:1883`, topic `course/<TEAM_ID>/greenhouse/#`.
5. Click the indoor DHT22 and drag temperature above 30 °C: within 5 s the blue FAN LED turns on (rule mode).
   Above 35 °C the heater is cut off and an `OVERHEAT` alarm is published.

Mode B also needs the local stack: `make up && make bridge-on && make sim-external` (see TASKS.md 7.2).

## Notes
- `TEAM_ID` defaults to `gh-change-me`; PlatformIO overrides it with `-DTEAM_ID=\"...\"` in `platformio.ini`,
  and `pack_wokwi.py` writes your `.env` value into the bundle's `config.h`.
- Timestamps are epoch ms: from NTP in `SRC_HW`, from the plant's `sim/env.ts` in `SRC_PLANT` (so every timer
  runs on simulated time, exactly like the Python edge).
- PubSubClient's buffer is raised to 2048 B (`MQTT_BUFFER_BYTES` in `config.h`): the default is 256 B, and a twin
  forecast message can reach about 1300 B with its topic. PubSubClient drops messages that do not fit.
