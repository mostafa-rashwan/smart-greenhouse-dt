"""Check that firmware/diagram.json wiring matches config.h pins, and config.h thresholds match the contract.

Why: the circuit (Wokwi diagram), the firmware (config.h) and the spec (contracts/edge_logic.md) are three
copies of the same facts. This script fails loudly as soon as one of them drifts.
Usage: python tools/check_diagram.py   (from firmware/ or anywhere)
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

FW = Path(__file__).resolve().parents[1]
CONTRACT = FW.parent / "contracts" / "edge_logic.md"

# config.h pin define -> (diagram part id, part pin, expected part type)
PIN_MAP = {
    "PIN_DHT_IN": ("dht_in", "SDA", "wokwi-dht22"),
    "PIN_DHT_OUT": ("dht_out", "SDA", "wokwi-dht22"),
    "PIN_SOIL": ("soil", "SIG", "wokwi-potentiometer"),
    "PIN_LIGHT": ("ldr", "AO", "wokwi-photoresistor-sensor"),
    "PIN_FAN": ("relay_fan", "IN", "wokwi-relay-module"),
    "PIN_PUMP": ("relay_pump", "IN", "wokwi-relay-module"),
    "PIN_HEATER": ("relay_heater", "IN", "wokwi-relay-module"),
    "PIN_GROW": ("r_grow", "1", "wokwi-resistor"),
    "PIN_SDA": ("oled", "SDA", "board-ssd1306"),
    "PIN_SCL": ("oled", "SCL", "board-ssd1306"),
}

# config.h threshold define -> regex that extracts the same number from edge_logic.md
THRESHOLDS = {
    "FAN_ON_C": r"\| fan \| `temp > ([\d.]+)`",
    "FAN_OFF_C": r"\| fan \| [^|]+\| `temp < ([\d.]+)`",
    "HEATER_ON_C": r"\| heater \| `temp < ([\d.]+)`",
    "HEATER_OFF_C": r"\| heater \| [^|]+\| `temp > ([\d.]+)`",
    "PUMP_ON_PCT": r"\| pump \| `soil < ([\d.]+)`",
    "PUMP_OFF_PCT": r"\| pump \| [^|]+\| `soil > ([\d.]+)`",
    "GROW_ON_LUX": r"`lux < (\d+)` → \d+",
    "GROW_DUTY": r"`lux < \d+` → (\d+)",
    "GROW_OFF_LUX": r"`lux > (\d+)`",
    "PHOTO_START_H": r"hour in \[(\d+):00",
    "PHOTO_END_H": r"hour in \[\d+:00, (\d+):00\)",
    "T_CUTOFF_C": r"`T_last ≥ ([\d.]+)` → heater OFF",
    "T_FAN_FORCE_C": r"`T_last ≥ ([\d.]+)` → fan forced",
    "NULL_LIMIT": r"(\d+) or more consecutive `null`",
    "PUMP_MAX_MS": r"ON continuously for \*\*≥ (\d+) s\*\*",
    "PUMP_LOCK_MS": r"locked out for (\d+) s",
    "WATCHDOG_MS": r"`now − last_twin_ts > ([\d ]+) ms`",
    "T_UNDER_C": r"\| `UNDERTEMP` \| `temp ≤ ([\d.]+)`",
    "SOIL_DRY_PCT": r"\| `SOIL_DRY` \| `soil < ([\d.]+)`",
    "ALARM_EVERY_MS": r"at most one alarm per code per (\d+) s",
    "STATE_EVERY_MS": r"at least every (\d+) s",
}
SECONDS_TO_MS = {"PUMP_MAX_MS", "PUMP_LOCK_MS", "ALARM_EVERY_MS", "STATE_EVERY_MS"}


def defines(text: str) -> dict[str, str]:
    """`#define NAME value` pairs from a header (first token of the value)."""
    return {m.group(1): m.group(2) for m in re.finditer(r"^#define\s+(\w+)\s+(\S+)", text, re.M)}


def main() -> int:
    """Return 0 when everything matches, 1 otherwise (and print each problem)."""
    cfg = defines((FW / "src" / "config.h").read_text(encoding="utf-8"))
    diagram = json.loads((FW / "diagram.json").read_text(encoding="utf-8"))
    types = {p["id"]: p["type"] for p in diagram["parts"]}
    esp_links: dict[str, set[str]] = {}
    for a, b, *_ in diagram["connections"]:
        for x, y in ((a, b), (b, a)):
            if x.startswith("esp:"):
                esp_links.setdefault(y, set()).add(x.split(":", 1)[1])
    errors: list[str] = []

    for name, (part, pin, ptype) in PIN_MAP.items():
        if name not in cfg:
            errors.append(f"config.h: missing {name}")
            continue
        gpio = f"D{cfg[name]}"
        if types.get(part) != ptype:
            errors.append(f"diagram: part '{part}' should be {ptype}, found {types.get(part)}")
        linked = esp_links.get(f"{part}:{pin}", set())
        if gpio not in linked:
            errors.append(f"{name}={cfg[name]}: diagram wires {part}:{pin} to {sorted(linked) or 'nothing'}, not esp:{gpio}")

    contract = CONTRACT.read_text(encoding="utf-8")
    for name, pattern in THRESHOLDS.items():
        m = re.search(pattern, contract)
        if not m:
            errors.append(f"contract: could not find value for {name} (pattern {pattern!r})")
            continue
        expected = float(m.group(1).replace(" ", ""))
        if name in SECONDS_TO_MS:
            expected *= 1000
        got = cfg.get(name)
        if got is None or abs(float(got) - expected) > 1e-9:
            errors.append(f"config.h {name}={got} but contract says {expected:g}")

    for e in errors:
        print("FAIL:", e)
    if errors:
        return 1
    print(f"OK: {len(PIN_MAP)} pins match diagram.json, {len(THRESHOLDS)} thresholds match edge_logic.md")
    return 0


if __name__ == "__main__":
    sys.exit(main())
