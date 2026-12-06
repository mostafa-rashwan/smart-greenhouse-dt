# 4 Hardware Design (virtual prototype)

## 4.1 Honesty statement

No hardware was purchased. The physical layer is a software greenhouse and the edge node is an ESP32 running
in the Wokwi browser simulator. This chapter gives the circuit, wiring, reference bill of materials and power
budget that a physical build would use, generated from the firmware's own configuration so that the drawing,
the firmware and the Wokwi circuit cannot disagree. [[TODO: confirm with the instructor that a virtual
prototype is accepted for the hardware criterion, and record the answer here]].

| Physical part | Virtual equivalent |
|---|---|
| ESP32 DevKit V1 | Wokwi ESP32 (same firmware binary) and the Python edge `ghdt.edge` |
| DHT22 x2, soil probe, BH1750 | Wokwi DHT22 x2, potentiometer, photoresistor; Python sensor models with datasheet noise |
| Fan, heater, pump, grow light | Wokwi relay modules + LEDs; Python actuator models with physical effect |
| Greenhouse box, weather | Python 2-node truth plant with seeded weather |

## 4.2 Schematic

![Reference schematic](../figures/schematic.png)

*Figure 4.1: reference schematic, drawn by `report/schematic/schematic.py` with the pins read from
`firmware/src/config.h`. Nets are joined by name labels.*

Design notes:
- **Sensors on 3.3 V:** DHT22 data lines have 10 kΩ pull-ups; the soil probe and light divider use ADC1 pins
  (GPIO34, GPIO35) because ADC2 is unavailable while Wi-Fi is on.
- **Relays:** 5 V relay modules with on-board transistor drivers, driven active-HIGH from 3.3 V GPIOs; their NO
  contacts switch the 12 V loads. 1N4007 flyback diodes clamp the motors' back-EMF.
- **Grow light:** IRLZ44N logic-level MOSFET (fully on at 3.3 V gate drive is marginal for high currents but
  adequate for a 1.2 A strip), 220 Ω gate resistor against ringing, 100 kΩ pull-down so the strip stays off
  during boot.
- **Power:** a 12 V adapter feeds the loads; a buck converter makes 5 V for the ESP32 VIN and the relay coils;
  the ESP32's on-board regulator supplies 3.3 V to the sensors.

## 4.3 Wiring table

<!-- src: report/tables/wiring.md (generated; checked against firmware/diagram.json) -->

| config.h | ESP32 pin | Signal | Physical build | Notes |
|---|---|---|---|---|
| `PIN_DHT_IN` | GPIO4 | Inside air T / RH | DHT22 #1 DATA | 10 kΩ pull-up |
| `PIN_DHT_OUT` | GPIO13 | Outside air T / RH | DHT22 #2 DATA | 10 kΩ pull-up |
| `PIN_SOIL` | GPIO34 | Soil moisture | Capacitive probe AOUT | ADC1; raw 3000 dry, 1200 wet |
| `PIN_LIGHT` | GPIO35 | Light | LDR divider (BH1750 on I2C in a physical build) | ADC1 |
| `PIN_FAN` | GPIO26 | Fan relay | Relay IN ch 1 | active HIGH |
| `PIN_HEATER` | GPIO25 | Heater relay | Relay IN ch 3 | cut-off at 35 °C |
| `PIN_PUMP` | GPIO27 | Pump relay | Relay IN ch 2 | 30 s max ON, 60 s lock-out |
| `PIN_GROW` | GPIO32 | Grow PWM | IRLZ44N gate | LEDC PWM |
| `PIN_SDA` / `PIN_SCL` | GPIO21 / GPIO22 | I2C | SSD1306 OLED 0x3C | module pull-ups |

## 4.4 Reference bill of materials

Reference cost for a physical build; **not purchased**; approximate prices, not re-verified.
Total about **2135 EGP** <!-- src: report/tables/bom.md -->; the full itemised list with the "simulated by"
column is in `report/tables/bom.md`. If real data were required, the minimum purchase is an ESP32, one DHT22 and
jumper wires, about 500 EGP <!-- src: report/tables/bom.md -->.

## 4.5 Power budget

Datasheet typical values, every load on at once <!-- src: report/tables/power_budget.md -->:

| Rail | Main loads | Current | Power |
|---|---|---|---|
| 5 V | ESP32 Wi-Fi peak 240 mA, 3 relay coils 225 mA, sensors and OLED | 493 mA | 2.47 W |
| 12 V | heater 1.75 A, grow strip 1.2 A, pump 0.5 A, fan 0.18 A, buck input 0.24 A | 3.87 A | 46.5 W |

Recommended supply: **12 V / 5 A (60 W)**, a 5 V buck converter rated at least 2 A, and a 5 A slow-blow fuse
on the 12 V input. The fan/heater interlock in the edge logic means the real peak is lower.

## 4.6 Prototype images

The Wokwi circuit stands in for prototype photographs.

[[TODO: screenshot of the Wokwi circuit running, with the fan LED on, saved as report/figures/wokwi_circuit.png
(T12)]]

[[TODO: screenshot of the Wokwi serial monitor showing telemetry lines (T12)]]
