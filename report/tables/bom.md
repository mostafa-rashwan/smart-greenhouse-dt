# Reference bill of materials

**Reference cost for a physical build; not purchased; virtual equivalents used.** Prices are approximate Egyptian retail prices in EGP from the original plan's estimates (not re-verified; check a local shop such as RAM Electronics or Future Electronics before buying).

| # | Item | Qty | Unit (EGP, approx.) | Total (EGP) | Simulated by |
|---|---|---|---|---|---|
| 1 | ESP32 DevKit V1 (38-pin, ESP-WROOM-32) | 1 | 300 | 300 | Wokwi `wokwi-esp32-devkit-v1` + Python edge (`ghdt.edge`) |
| 2 | DHT22 (AM2302) temperature / humidity | 2 | 170 | 340 | Wokwi `wokwi-dht22` x2; Python DHT22 noise model |
| 3 | Capacitive soil-moisture sensor v1.2 | 1 | 60 | 60 | Wokwi potentiometer (raw ADC); Python soil model |
| 4 | BH1750 light sensor (GY-302) | 1 | 90 | 90 | Wokwi photoresistor (converted to lux); Python BH1750 model |
| 5 | SSD1306 0.96" OLED, I2C | 1 | 150 | 150 | Wokwi `board-ssd1306` |
| 6 | Relay module 1-channel 5 V (SRD-05VDC) | 3 | 40 | 120 | Wokwi `wokwi-relay-module` + LED x3 |
| 7 | IRLZ44N logic-level N-MOSFET | 1 | 25 | 25 | Wokwi LED on GPIO32 (PWM); Python grow-light model |
| 8 | 12 V DC fan 80 mm | 1 | 100 | 100 | Python fan model (air exchange x multiplier) |
| 9 | 12 V heater (21 W lamp / PTC element) | 1 | 80 | 80 | Python heater model with warm-up lag |
| 10 | 12 V mini water pump + tubing | 1 | 150 | 150 | Python pump model (soil moisture rise) |
| 11 | 12 V LED grow strip, 1 m | 1 | 80 | 80 | Python grow-light model (PWM lux) |
| 12 | 12 V / 5 A power adapter | 1 | 200 | 200 | not needed (simulated) |
| 13 | LM2596 buck converter 12 V -> 5 V | 1 | 60 | 60 | not needed (simulated) |
| 14 | 1N4007 diodes, resistors (10k, 220R, 100k), LDR | 1 | 30 | 30 | Wokwi resistors |
| 15 | Breadboard + jumper wires | 1 | 100 | 100 | Wokwi wiring |
| 16 | Enclosure / mini greenhouse frame | 1 | 250 | 250 | Python 2-node truth plant (`ghdt.plant`) |
| | **Total** | | | **2135** | |

Minimum purchase if the instructor requires real data: ESP32 + one DHT22 + jumper wires, about 500 EGP (`SENSOR_SOURCE=SRC_HW` in the firmware).
