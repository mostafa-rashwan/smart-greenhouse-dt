"""Wokwi software-in-the-loop check (T12, mode B). Needs a human: skipped unless GHDT_INT=1 and GHDT_WOKWI=1.

Run while `bash scripts/wokwi_sil.sh` is running (local stack + HiveMQ bridge + `ghdt-sim --edge external` +
twin + recorder) and the firmware built with `--source plant` is running on wokwi.com. The test listens on the
local broker (the bridge brings the firmware's messages in) and checks:
  1. telemetry with `src: "wokwi"` arrives every 5 s +- 1 s (message ts);
  2. the firmware's `temp` tracks the hidden `sim/truth.T_a` within 1 °C (it reads the plant through sim/env,
     plus DHT22-like noise and bias);
  3. `{"set": {"fan": 1}}` -> `state.act.fan == 1`, and the plant's temperature slope changes within 60 s;
  4. L2 latency (cmd published -> state with that id received) via HiveMQ -> report/tables/latency_wokwi.md.
At the end the edge is put back in `rule` mode.
"""

from __future__ import annotations

import json
import os
import statistics
import threading
import time
import uuid
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(
    os.environ.get("GHDT_INT") != "1" or os.environ.get("GHDT_WOKWI") != "1",
    reason="needs GHDT_INT=1 GHDT_WOKWI=1 and the firmware running on wokwi.com (see firmware/SIL.md)",
)

ROOT = Path(__file__).resolve().parents[2]
N_LATENCY = 10


class Listener:
    """Records every message under the team prefix (local broker)."""

    def __init__(self, settings, topics) -> None:  # noqa: ANN001
        import paho.mqtt.client as mqtt

        self.t = topics
        self.msgs: list[tuple[float, str, dict]] = []
        self.lock = threading.Lock()
        self.c = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
        self.c.on_message = self._on
        self.c.connect(settings.mqtt_host, settings.mqtt_port)
        self.c.subscribe(f"{topics.prefix}/#", qos=1)
        self.c.loop_start()

    def _on(self, _c, _u, m) -> None:  # noqa: ANN001
        try:
            payload = json.loads(m.payload)
        except ValueError:
            return
        with self.lock:
            self.msgs.append((time.monotonic(), m.topic, payload))

    def of(self, topic: str, since: float = 0.0) -> list[tuple[float, dict]]:
        with self.lock:
            return [(w, p) for (w, tp, p) in self.msgs if tp == topic and w >= since]

    def wait_state(self, cid: str, since: float, timeout: float) -> tuple[float, dict] | None:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            for w, st in self.of(self.t.state, since):
                if (st.get("last_cmd") or {}).get("id") == cid:
                    return w, st
            time.sleep(0.02)
        return None

    def send(self, payload: dict) -> float:
        t0 = time.monotonic()
        self.c.publish(self.t.cmd, json.dumps(payload), qos=1).wait_for_publish(5)
        return t0

    def close(self) -> None:
        self.c.loop_stop()
        self.c.disconnect()


def _slope(points: list[tuple[int, float]]) -> float:
    """Least-squares slope (°C/s) of (ts_ms, value) points."""
    xs = [p[0] / 1000.0 for p in points]
    ys = [p[1] for p in points]
    mx, my = statistics.fmean(xs), statistics.fmean(ys)
    den = sum((x - mx) ** 2 for x in xs)
    return sum((x - mx) * (y - my) for x, y in zip(xs, ys, strict=True)) / den


def test_wokwi_closes_the_loop():
    from ghdt.common.settings import Settings
    from ghdt.common.topics import Topics

    s = Settings.load()
    assert s.team_id != "gh-change-me", "set a unique TEAM_ID in .env (the bridge uses the public broker)"
    t = Topics(s.team_id)
    bus = Listener(s, t)
    try:
        # 1. cadence of the firmware's telemetry (60 s of samples)
        time.sleep(62)
        tel = [p for _, p in bus.of(t.telemetry) if p.get("src") == "wokwi"]
        assert len(tel) >= 10, f"only {len(tel)} wokwi telemetry messages: is the Wokwi simulation running?"
        gaps = [b["ts"] - a["ts"] for a, b in zip(tel, tel[1:], strict=False)]
        assert all(4000 <= g <= 6000 for g in gaps), sorted(set(gaps))

        # 2. firmware temp vs hidden truth at the same sim time
        truth = {p["ts"]: p["T_a"] for _, p in bus.of(t.sim_truth)}
        pairs = [(m["temp"], truth[m["ts"]]) for m in tel if m.get("temp") is not None and m["ts"] in truth]
        if len(pairs) < 5:  # ts may differ by a few ms: match the nearest truth sample instead
            keys = sorted(truth)
            pairs = []
            for m in tel:
                if m.get("temp") is None or not keys:
                    continue
                k = min(keys, key=lambda k, ts=m["ts"]: abs(k - ts))
                if abs(k - m["ts"]) <= 2500:
                    pairs.append((m["temp"], truth[k]))
        assert len(pairs) >= 5, "no telemetry/truth pairs"
        worst = max(abs(a - b) for a, b in pairs)
        assert worst <= 1.0, f"firmware temp differs from truth by up to {worst:.2f} °C"

        # 3. fan ON -> state confirms, plant slope changes within 60 s
        before = [(p["ts"], p["T_a"]) for _, p in bus.of(t.sim_truth)][-12:]
        cid = f"sil-fan-{uuid.uuid4().hex[:6]}"
        t0 = bus.send({"v": 1, "id": cid, "src": "cli", "ts": tel[-1]["ts"], "set": {"fan": 1}})
        got = bus.wait_state(cid, t0, 20)
        assert got and got[1]["act"]["fan"] == 1, got
        time.sleep(60)
        after = [(p["ts"], p["T_a"]) for w, p in bus.of(t.sim_truth, t0 + 5)]
        assert len(before) >= 6 and len(after) >= 6, (len(before), len(after))
        s_before, s_after = _slope(before), _slope(after)
        assert abs(s_after - s_before) > 1e-4, f"slope unchanged: {s_before:.5f} -> {s_after:.5f} °C/s"

        # 4. L2 latency through HiveMQ (toggle the fan)
        lat = []
        for i in range(N_LATENCY):
            cid = f"sil-l2-{i}-{uuid.uuid4().hex[:4]}"
            t0 = bus.send({"v": 1, "id": cid, "src": "cli", "ts": tel[-1]["ts"], "set": {"fan": i % 2}})
            got = bus.wait_state(cid, t0, 20)
            assert got, f"no state for {cid}"
            lat.append((got[0] - t0) * 1000.0)
            time.sleep(1.0)
        lat.sort()
        p95 = lat[min(len(lat) - 1, int(round(0.95 * (len(lat) - 1))))]
        table = "\n".join(
            [
                "# Loop latency, mode B (Wokwi firmware via broker.hivemq.com)",
                "",
                "Local observer -> local Mosquitto -> bridge -> HiveMQ -> Wokwi ESP32 -> back. "
                "Wall clock of one client.",
                "",
                "| metric | what | n | mean | p50 | p95 | max |",
                "|---|---|---|---|---|---|---|",
                f"| L2 | `cmd` published -> `state` with that id received | {len(lat)} "
                f"| {statistics.fmean(lat):.0f} | {statistics.median(lat):.0f} "
                f"| {p95:.0f} | {max(lat):.0f} |",
                "",
                f"Also checked: telemetry cadence 5 s +- 1 s ({len(tel)} samples), firmware temp vs truth "
                f"max |error| {worst:.2f} °C ({len(pairs)} pairs), fan command changed the plant slope "
                f"{s_before * 3600:.2f} -> {s_after * 3600:.2f} °C/h.",
                "",
            ]
        )
        (ROOT / "report" / "tables" / "latency_wokwi.md").write_text(table, encoding="utf-8", newline="\n")
    finally:
        last = bus.of(t.telemetry)
        ts = last[-1][1]["ts"] if last else 0
        bus.send({"v": 1, "id": f"sil-end-{uuid.uuid4().hex[:4]}", "src": "cli", "ts": ts, "mode": "rule"})
        bus.close()
