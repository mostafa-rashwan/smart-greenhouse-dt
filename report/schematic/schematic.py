"""Reference schematic of the greenhouse edge node, drawn with schemdraw (T13, report chapter 4).

Why: nothing was purchased, so the report's hardware chapter shows the circuit a physical build would use.
The pins come from `firmware/src/config.h` (the same file the firmware compiles), so the drawing cannot drift
from the code. Nets are joined by name labels (standard schematic practice) instead of long wires:
  * ESP32 DevKit V1 in the middle; every used GPIO ends in a net label (DHT_IN, FAN, ...).
  * Sensors (left): 2 x DHT22 with 10 kOhm pull-ups, capacitive soil probe on ADC1, LDR divider standing in for
    the BH1750 (Wokwi has no BH1750), SSD1306 OLED on I2C.
  * Actuators (right): 3 relay modules switching 12 V loads (fan, heater lamp, pump) with 1N4007 flyback diodes,
    IRLZ44N logic-level MOSFET driving the PWM grow-light strip.
  * Power (bottom): 12 V adapter -> 12 V rail; buck converter -> 5 V rail (ESP32 VIN, relay coils); the ESP32's
    on-board regulator gives 3V3 for the sensors.
Run: `python report/schematic/schematic.py` -> report/figures/schematic.svg + .png, then the tables
(wiring, bom, power_budget, topics) via `tables.py`.
"""

# ruff: noqa: E501  (long markdown / label strings are clearer unwrapped)
from __future__ import annotations

import re
import sys
from pathlib import Path

import schemdraw
import schemdraw.elements as elm

ROOT = Path(__file__).resolve().parents[2]
FIG = ROOT / "report" / "figures"
CONFIG_H = ROOT / "firmware" / "src" / "config.h"


def pins() -> dict[str, int]:
    """`PIN_*` defines from config.h, e.g. {"PIN_FAN": 26}."""
    text = CONFIG_H.read_text(encoding="utf-8")
    return {m.group(1): int(m.group(2)) for m in re.finditer(r"^#define\s+(PIN_\w+)\s+(\d+)", text, re.M)}


def net(d: schemdraw.Drawing, at: tuple[float, float], name: str, side: str = "right") -> None:
    """Dot plus a net-name label at a wire end (same name = same wire)."""
    loc = {"right": "right", "left": "left", "up": "top", "down": "bottom"}[side]
    d.add(elm.Dot(open=True).at(at).label(name, loc=loc, fontsize=10, color="#1f4e9a"))


def wire(d: schemdraw.Drawing, a: tuple[float, float], b: tuple[float, float]) -> None:
    """Straight wire between two points."""
    d.add(elm.Line().at(a).to(b))


def esp32(d: schemdraw.Drawing, p: dict[str, int]) -> None:
    """ESP32 block in the middle with one stub + net label per used pin."""
    left = [
        ("3V3", "3V3"),
        ("GND", "GND"),
        (f"GPIO{p['PIN_DHT_IN']}", "DHT_IN"),
        (f"GPIO{p['PIN_DHT_OUT']}", "DHT_OUT"),
        (f"GPIO{p['PIN_SOIL']} (ADC1)", "SOIL"),
        (f"GPIO{p['PIN_LIGHT']} (ADC1)", "LIGHT"),
        (f"GPIO{p['PIN_SDA']} SDA", "SDA"),
        (f"GPIO{p['PIN_SCL']} SCL", "SCL"),
    ]
    right = [
        ("VIN (5 V)", "+5V"),
        ("GND", "GND"),
        (f"GPIO{p['PIN_FAN']}", "FAN"),
        (f"GPIO{p['PIN_HEATER']}", "HEATER"),
        (f"GPIO{p['PIN_PUMP']}", "PUMP"),
        (f"GPIO{p['PIN_GROW']} PWM", "GROW"),
    ]
    # schemdraw stacks side pins bottom-up, so add them reversed to read top-down
    ic_pins = [
        elm.IcPin(name=n, side="left", anchorname=f"L{i}") for i, (n, _) in reversed(list(enumerate(left)))
    ]
    ic_pins += [
        elm.IcPin(name=n, side="right", anchorname=f"R{i}") for i, (n, _) in reversed(list(enumerate(right)))
    ]
    ic = d.add(
        elm.Ic(pins=ic_pins, size=(8.0, 9), pinspacing=1.0, edgepadH=0.6)
        .at((0, 0))
        .label("ESP32 DevKit V1 (38-pin)", loc="top", fontsize=14)
    )
    for i, (_, netname) in enumerate(left):
        a = ic.absanchors[f"L{i}"]
        b = (a[0] - 1.2, a[1])
        wire(d, a, b)
        net(d, b, netname, "left")
    for i, (_, netname) in enumerate(right):
        a = ic.absanchors[f"R{i}"]
        b = (a[0] + 1.2, a[1])
        wire(d, a, b)
        net(d, b, netname, "right")


def module(
    d: schemdraw.Drawing,
    x: float,
    y: float,
    title: str,
    right: list[str],
    size: tuple[float, float] = (2.6, 3.0),
) -> elm.Ic:
    """Breakout-board block with pins on its right side (listed top-down) and its name above it."""
    ic_pins = [elm.IcPin(name=n, side="right", anchorname=n) for n in reversed(right)]
    return d.add(elm.Ic(pins=ic_pins, size=size).at((x, y)).label(title, loc="top", fontsize=10))


def ground_stub(d: schemdraw.Drawing, a: tuple[float, float]) -> None:
    """Short wire to the right then a ground symbol."""
    wire(d, a, (a[0] + 0.8, a[1]))
    d.add(elm.Ground().at((a[0] + 0.8, a[1])))


def to_net(d: schemdraw.Drawing, a: tuple[float, float], name: str, length: float = 3.0) -> None:
    """Wire to the right ending in a net label."""
    wire(d, a, (a[0] + length, a[1]))
    net(d, (a[0] + length, a[1]), name)


def dht(d: schemdraw.Drawing, x: float, y: float, title: str, data_net: str) -> None:
    """DHT22 with its 10 kOhm pull-up from DATA to 3V3."""
    ic = module(d, x, y, title, ["VCC", "DATA", "GND"])
    vcc, data = ic.absanchors["VCC"], ic.absanchors["DATA"]
    to_net(d, vcc, "3V3")
    to_net(d, data, data_net)
    px = vcc[0] + 1.6
    d.add(elm.Dot().at((px, vcc[1])))
    d.add(
        elm.Resistor(scale=0.5).at((px, vcc[1])).down().to((px, data[1])).label("10k", loc="bot", fontsize=9)
    )
    d.add(elm.Dot().at((px, data[1])))
    ground_stub(d, ic.absanchors["GND"])


def soil(d: schemdraw.Drawing, x: float, y: float) -> None:
    """Capacitive soil-moisture probe v1.2 (analog out, raw ADC 3000 dry ... 1200 wet)."""
    ic = module(d, x, y, "Capacitive soil probe", ["VCC", "AOUT", "GND"])
    to_net(d, ic.absanchors["VCC"], "3V3")
    to_net(d, ic.absanchors["AOUT"], "SOIL")
    ground_stub(d, ic.absanchors["GND"])


def oled(d: schemdraw.Drawing, x: float, y: float) -> None:
    """SSD1306 128x64 OLED on I2C (address 0x3C; pull-ups are on the module)."""
    ic = module(d, x, y, "SSD1306 OLED (I2C 0x3C)", ["VCC", "SDA", "SCL", "GND"], size=(2.6, 4.0))
    for name, target in (("VCC", "3V3"), ("SDA", "SDA"), ("SCL", "SCL")):
        to_net(d, ic.absanchors[name], target)
    ground_stub(d, ic.absanchors["GND"])


def ldr(d: schemdraw.Drawing, x: float, y: float) -> None:
    """LDR + 10 kOhm divider: the light input (BH1750 in the reference BOM, LDR in Wokwi)."""
    net(d, (x, y), "3V3", "left")
    d.add(elm.Photoresistor().at((x, y)).right(2.5).label("LDR GL5528", fontsize=9))
    mid = (x + 2.5, y)
    d.add(elm.Dot().at(mid))
    wire(d, mid, (mid[0], mid[1] - 1.2))
    net(d, (mid[0], mid[1] - 1.2), "LIGHT", "down")
    d.add(elm.Resistor().at(mid).right(2.5).label("10k", fontsize=9))
    d.add(elm.Ground().at((x + 5.0, y)))
    d.add(
        elm.Label(label="(BH1750 on I2C in a physical build)", fontsize=8, color="#666").at(
            (x + 2.5, y + 1.4)
        )
    )


def relay_channel(d: schemdraw.Drawing, x: float, y: float, net_in: str, load: str, motor: bool) -> None:
    """Relay module (coil driver on board, 5 V coil) whose NO contact switches a 12 V load with a flyback diode."""
    ic_pins = [
        elm.IcPin(name="NO", side="right", anchorname="NO"),
        elm.IcPin(name="COM", side="right", anchorname="COM"),
        elm.IcPin(name="GND", side="left", anchorname="GND"),
        elm.IcPin(name="IN", side="left", anchorname="IN"),
        elm.IcPin(name="VCC", side="left", anchorname="VCC"),
    ]
    ic = d.add(
        elm.Ic(pins=ic_pins, size=(3.0, 3.0))
        .at((x + 2.0, y))
        .label(f"Relay module ({net_in})", loc="top", fontsize=10)
    )
    for name, target in (("VCC", "+5V"), ("IN", net_in)):
        a = ic.absanchors[name]
        wire(d, a, (a[0] - 1.6, a[1]))
        net(d, (a[0] - 1.6, a[1]), target, "left")
    g = ic.absanchors["GND"]
    wire(d, g, (g[0] - 0.8, g[1]))
    d.add(elm.Ground().at((g[0] - 0.8, g[1])))
    com, no = ic.absanchors["COM"], ic.absanchors["NO"]
    wire(d, com, (com[0] + 1.0, com[1]))
    net(d, (com[0] + 1.0, com[1]), "+12V", "down")
    # load from NO down to ground, flyback diode across it (cathode to the + side)
    top = (no[0] + 2.6, no[1])
    wire(d, no, top)
    d.add(elm.Dot().at(top))
    bot = (top[0], top[1] - 2.8)
    if motor:
        d.add(elm.Motor().at(top).down().to(bot).label(load, loc="bot", fontsize=9))
    else:
        d.add(elm.Lamp().at(top).down().to(bot).label(load, loc="bot", fontsize=9))
    d.add(elm.Dot().at(bot))
    d.add(elm.Ground().at(bot))
    dx = top[0] + 3.0
    wire(d, top, (dx, top[1]))
    d.add(elm.Diode().at((dx, bot[1])).up().to((dx, top[1])).label("1N4007", loc="bot", fontsize=8))
    wire(d, bot, (dx, bot[1]))


def grow(d: schemdraw.Drawing, x: float, y: float) -> None:
    """IRLZ44N logic-level MOSFET low-side switch for the 12 V LED grow strip, PWM from GPIO32."""
    net(d, (x, y), "GROW", "left")
    d.add(elm.Resistor().at((x, y)).right(2.5).label("220R", fontsize=9))
    node = (x + 2.5, y)
    d.add(elm.Dot().at(node))
    d.add(elm.Resistor().at(node).down(2.5).label("100k", loc="bot", fontsize=9))
    d.add(elm.Ground().at((node[0], node[1] - 2.5)))
    wire(d, node, (node[0] + 1.5, node[1]))
    fet = d.add(
        elm.NFet(bulk=False)
        .reverse()
        .anchor("gate")
        .at((node[0] + 1.5, node[1]))
        .label("IRLZ44N", loc="right", fontsize=9)
    )
    src, drn = fet.absanchors["source"], fet.absanchors["drain"]
    d.add(elm.Ground().at(src))
    led_top = (drn[0], drn[1] + 2.6)
    d.add(elm.LED().at(led_top).down().to(drn).label("12 V LED grow strip", loc="bot", fontsize=9))
    net(d, led_top, "+12V", "up")


def power(d: schemdraw.Drawing, x: float, y: float) -> None:
    """12 V adapter -> 12 V rail; buck converter -> 5 V rail."""
    d.add(elm.SourceV().at((x, y - 2.0)).up().to((x, y)).label("12 V / 5 A adapter", loc="bot", fontsize=9))
    d.add(elm.Ground().at((x, y - 2.0)))
    node = (x + 1.5, y)
    wire(d, (x, y), node)
    d.add(elm.Dot().at(node))
    wire(d, node, (node[0], node[1] + 1.2))
    net(d, (node[0], node[1] + 1.2), "+12V", "up")
    wire(d, node, (node[0] + 1.5, node[1]))
    reg = d.add(
        elm.VoltageRegulator()
        .anchor("in")
        .at((node[0] + 1.5, node[1]))
        .right()
        .label("Buck 12 V -> 5 V (LM2596)", loc="top", fontsize=9)
    )
    out = reg.absanchors["out"]
    wire(d, out, (out[0] + 1.5, out[1]))
    net(d, (out[0] + 1.5, out[1]), "+5V")
    d.add(elm.Ground().at(reg.absanchors["gnd"]))
    d.add(
        elm.Label(label="3V3 rail: ESP32 on-board AMS1117 regulator (from VIN)", fontsize=9, color="#666").at(
            (x + 4.5, y - 3.0)
        )
    )


def draw(out_dir: Path = FIG) -> list[Path]:
    """Draw the full schematic and save SVG + PNG; returns the written paths."""
    p = pins()
    schemdraw.use("matplotlib")
    d = schemdraw.Drawing(show=False, fontsize=11)
    d.config(unit=2.5)
    esp32(d, p)
    dht(d, -19, 9.0, "DHT22 inside", "DHT_IN")
    dht(d, -19, 3.5, "DHT22 outside", "DHT_OUT")
    soil(d, -19, -2.0)
    oled(d, -19, -8.5)
    ldr(d, -19, -13.0)
    relay_channel(d, 12, 9.0, "FAN", "Fan 12 V", motor=True)
    relay_channel(d, 12, 3.0, "HEATER", "Heater 12 V", motor=False)
    relay_channel(d, 12, -3.0, "PUMP", "Pump 12 V", motor=True)
    grow(d, 12, -10.0)
    power(d, -5, -12.0)
    d.add(
        elm.Label(
            label="Smart greenhouse edge node: reference schematic (pins from firmware/src/config.h; not built, simulated in Wokwi)",
            fontsize=12,
        ).at((2, 14.0))
    )
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = [out_dir / "schematic.svg", out_dir / "schematic.png"]
    d.save(str(paths[0]))
    d.save(str(paths[1]), dpi=150)
    return paths


def main() -> int:
    """Draw the schematic, then build the hardware tables."""
    for path in draw():
        print("wrote", path.relative_to(ROOT))
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import tables  # noqa: PLC0415  (sibling script, not a package)

    for path in tables.build_all():
        print("wrote", path.relative_to(ROOT))
    return 0


if __name__ == "__main__":
    sys.exit(main())
