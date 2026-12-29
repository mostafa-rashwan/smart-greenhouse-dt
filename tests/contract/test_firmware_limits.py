"""The firmware's MQTT buffer must hold every message it subscribes to.

PubSubClient drops larger packets without an error. `twin/predict` is the edge watchdog's heartbeat, so a
dropped one puts the real firmware into TWIN_OFFLINE fallback although the twin is running.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from ghdt.common.topics import Topics
from ghdt.edge.logic import EdgeLogic
from ghdt.plant.plant import Plant
from ghdt.twin.engine import TwinEngine

CONFIG_H = Path(__file__).resolve().parents[2] / "firmware" / "src" / "config.h"
PUBSUB_OVERHEAD = 10  # MQTT fixed header, topic length and packet id
WORST_REASON = (  # the longest text the controller can build: all four actuators change at once
    "fan: T_off(+30m)=-10.0 < 27.0 and T=-10.0 < 28.5; heater: T_off(+30m)=-10.0 > 19.5 and T=-10.0 > 18.0; "
    "pump: soil=100.0 < 45.0 (latched), pulse; grow: outside photoperiod"
)


def test_largest_predict_fits_the_firmware_buffer() -> None:
    buffer = int(re.search(r"#define MQTT_BUFFER_BYTES (\d+)", CONFIG_H.read_text(encoding="utf-8")).group(1))
    plant, edge, engine = Plant(1, 1_781_524_800_000), EdgeLogic(mode="twin"), TwinEngine()
    for _ in range(400):  # past 30 min, so the matured-forecast fields are filled in too
        plant.step(5.0, edge.actuators)
        predict, _, _ = engine.on_telemetry(edge.on_sample(plant.read_sensors())[0])
    predict["decision"] = {"fan": 0, "heater": 0, "pump": 1, "grow": 80, "reason": WORST_REASON}
    payload = json.dumps(predict, separators=(",", ":"))
    size = len(payload) + len(Topics("gh-xxxxxx").predict) + PUBSUB_OVERHEAD
    assert size <= buffer, f"twin/predict needs {size} bytes, firmware buffer is {buffer}"
