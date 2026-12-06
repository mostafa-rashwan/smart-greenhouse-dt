# Power budget (reference, physical build)

Typical datasheet values, worst case = every load ON at once (the edge logic never runs fan and heater together, so the real peak is lower). Not measured: nothing was built.

## 5 V rail (buck converter; 3.3 V loads come from the ESP32's on-board regulator, so their current is drawn from VIN)

| Component | V | Typical mA | Qty | Total mA | Source |
|---|---|---|---|---|---|
| ESP32 DevKit (Wi-Fi TX peak; avg ~80 mA) | 5 | 240 | 1 | 240 | Espressif ESP32 datasheet v4, table 'RF power consumption' |
| DHT22 (measuring) | 3.3 | 1.5 | 2 | 3 | Aosong AM2302 datasheet |
| Capacitive soil probe v1.2 | 3.3 | 5 | 1 | 5 | module spec (TLC555 based), typical |
| BH1750 (active) | 3.3 | 0.12 | 1 | 0.12 | ROHM BH1750FVI datasheet |
| SSD1306 OLED (half the pixels on) | 3.3 | 20 | 1 | 20 | SSD1306 module spec, typical |
| Relay coil + LED (SRD-05VDC) | 5 | 75 | 3 | 225 | Songle SRD datasheet: 0.36 W coil = 71.4 mA at 5 V |
| **5 V rail total** | | | | **493** | = 2.47 W |

## 12 V rail (adapter)

| Component | V | Typical mA | Qty | Total mA | Source |
|---|---|---|---|---|---|
| Fan 80 mm 12 V | 12 | 180 | 1 | 180 | typical 80 mm DC fan label (0.15 to 0.2 A) |
| Mini diaphragm pump 12 V (R385) | 12 | 500 | 1 | 500 | R385 pump spec, 0.5 to 0.7 A |
| Heater 21 W lamp | 12 | 1750 | 1 | 1750 | P = 21 W -> I = 21 / 12 |
| LED grow strip 1 m (5050, 14.4 W/m) | 12 | 1200 | 1 | 1200 | strip spec 14.4 W/m at 100 % duty |
| Buck converter input (5 V rail at 85 % efficiency) | 12 | 242 | 1 | 242 | LM2596 datasheet efficiency ~85 % |
| **12 V total, worst case** | | | | **3872** | = 46.5 W |

## Recommendation

- Worst case 3.87 A at 12 V (46 W); with the fan/heater interlock about 3.69 A.
- Use a **12 V / 5 A (60 W) adapter**: at least 25 % headroom over the worst case, and the heater's cold inrush is covered.
- 5 V buck converter rated **2 A or more** (load ~0.5 A); a 1 A rating would run near its limit at Wi-Fi TX peaks plus three relay coils.
- Fuse the 12 V input (5 A slow-blow). Flyback diodes (1N4007) across the fan and pump motors.
