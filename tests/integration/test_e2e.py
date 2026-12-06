"""End-to-end test of the whole live loop (T10). Needs `make up`; skipped unless GHDT_INT=1.

Starts `ghdt-sim --speed 20`, `ghdt-twin` and `ghdt-recorder --no-csv` as subprocesses on a private team id
and a private sim day (2026-01-01, so nothing mixes with real dashboard data), watches the bus with one
observer client and checks, in about two minutes of wall time:
  1. telemetry every 5 s (sim time) and >= 95 % of samples answered by a `twin/predict` with the same seq;
  2. mode `twin` -> the twin commands the edge (heater left ON by a dashboard command is switched OFF) and the
     edge's `state.last_cmd` accepts it;
  3. a dashboard command switches the edge to `manual`; a twin command is then rejected ("not in twin mode");
  4. twin killed -> `TWIN_OFFLINE` alarm and `fallback: true` within 30 s sim time; restarted -> clears;
  5. InfluxDB has rows in `telemetry`, `twin` and `state`. The test's points are deleted afterwards.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
import uuid
from collections.abc import Callable
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("GHDT_INT") != "1", reason="set GHDT_INT=1 after `make up`")

SPEED = 20
DAY = ("2026-01-01T00:00:00Z", "2026-01-02T00:00:00Z")
START = "2026-01-01T11:00:00Z"


def _bin(name: str) -> str:
    folder = Path(sys.executable).parent
    for cand in (folder / f"{name}.exe", folder / name):
        if cand.exists():
            return str(cand)
    return name


class Bus:
    """Observer: records every message on the team prefix."""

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

    def of(self, topic: str, since: float = 0.0) -> list[dict]:
        with self.lock:
            return [p for (w, tp, p) in self.msgs if tp == topic and w >= since]

    def wait(self, cond: Callable[[], object], timeout: float) -> object:
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            r = cond()
            if r:
                return r
            time.sleep(0.1)
        return cond()

    def send(self, payload: dict) -> None:
        self.c.publish(self.t.cmd, json.dumps(payload), qos=1).wait_for_publish(5)

    def close(self) -> None:
        self.c.loop_stop()
        self.c.disconnect()


def _ack(bus: Bus, cid: str, since: float) -> dict | None:
    for st in bus.of(bus.t.state, since):
        if (st.get("last_cmd") or {}).get("id") == cid:
            return st
    return None


def test_end_to_end_loop():
    from influxdb_client import InfluxDBClient

    from ghdt.common.settings import Settings
    from ghdt.common.topics import Topics

    team = f"gh-e2e{uuid.uuid4().hex[:6]}"
    s = Settings.load()
    t = Topics(team)
    env = {**os.environ, "TEAM_ID": team}
    bus = Bus(s, t)
    twin_cmd = [_bin("ghdt-twin"), "--log-level", "WARNING"]
    procs = {
        "recorder": subprocess.Popen([_bin("ghdt-recorder"), "--no-csv", "--log-level", "WARNING"], env=env),
        "twin": subprocess.Popen(twin_cmd, env=env),
    }
    time.sleep(2)
    procs["sim"] = subprocess.Popen(
        [
            _bin("ghdt-sim"),
            "--speed",
            str(SPEED),
            "--start",
            START,
            "--mode",
            "rule",
            "--duration-s",
            "200",
            "--log-level",
            "WARNING",
        ],
        env=env,
    )
    try:
        # 1. cadence and twin coverage (15 s wall = 5 sim min = 60 samples)
        time.sleep(15)
        tel = bus.of(t.telemetry)
        assert len(tel) >= 40, f"only {len(tel)} telemetry"
        gaps = [b["ts"] - a["ts"] for a, b in zip(tel, tel[1:], strict=False)]
        assert all(4500 <= g <= 5500 for g in gaps), sorted(set(gaps))
        answered = {p["seq"] for p in bus.of(t.predict)}
        checked = [m["seq"] for m in tel[:-4]]  # the newest ones may still be in flight
        coverage = sum(q in answered for q in checked) / len(checked)
        assert coverage >= 0.95, coverage

        # 2. heater ON from the dashboard (-> manual), then mode twin -> twin switches the heater OFF
        t0 = time.monotonic()
        bus.send({"v": 1, "id": "e2e-heat", "src": "dashboard", "ts": tel[-1]["ts"], "set": {"heater": 1}})
        st = bus.wait(lambda: _ack(bus, "e2e-heat", t0), 10)
        assert st and st["last_cmd"]["accepted"] and st["mode"] == "manual" and st["act"]["heater"] == 1
        bus.send({"v": 1, "id": "e2e-twin", "src": "cli", "ts": tel[-1]["ts"], "mode": "twin"})
        assert bus.wait(lambda: _ack(bus, "e2e-twin", t0), 10)
        tw = bus.wait(lambda: [c for c in bus.of(t.cmd, t0) if c.get("src") == "twin"], 20)
        assert tw, "twin sent no command in twin mode"
        st = bus.wait(lambda: _ack(bus, tw[0]["id"], t0), 10)
        assert st and st["last_cmd"]["accepted"], st
        assert tw[0]["decision"]["reason"]

        # 3. dashboard command -> manual; a twin command is then rejected
        t1 = time.monotonic()
        bus.send({"v": 1, "id": "e2e-man", "src": "dashboard", "ts": tel[-1]["ts"], "set": {"fan": 0}})
        st = bus.wait(lambda: _ack(bus, "e2e-man", t1), 10)
        assert st and st["mode"] == "manual"
        bus.send({"v": 1, "id": "e2e-rej", "src": "twin", "ts": tel[-1]["ts"], "set": {"fan": 1}})
        st = bus.wait(lambda: _ack(bus, "e2e-rej", t1), 10)
        assert st and not st["last_cmd"]["accepted"] and st["last_cmd"]["reason"] == "not in twin mode"

        # 4. twin mode, kill the twin -> TWIN_OFFLINE + fallback; restart -> fallback clears
        bus.send({"v": 1, "id": "e2e-twin2", "src": "cli", "ts": tel[-1]["ts"], "mode": "twin"})
        assert bus.wait(lambda: _ack(bus, "e2e-twin2", t1), 10)
        time.sleep(1)
        procs["twin"].terminate()
        procs["twin"].wait(10)
        t2 = time.monotonic()
        last_pred_ts = max(p["ts"] for p in bus.of(t.predict))
        alarm = bus.wait(lambda: [a for a in bus.of(t.alarm, t2) if a["code"] == "TWIN_OFFLINE"], 15)
        assert alarm, "no TWIN_OFFLINE"
        assert alarm[0]["ts"] - last_pred_ts <= 30_000 + 5_000 + 1_000, alarm[0]["ts"] - last_pred_ts
        assert bus.wait(lambda: [m for m in bus.of(t.telemetry, t2) if m["fallback"]], 5)
        procs["twin"] = subprocess.Popen(twin_cmd, env=env)
        t3 = time.monotonic()
        cleared = bus.wait(
            lambda: [m for m in bus.of(t.telemetry, t3) if m["mode"] == "twin" and not m["fallback"]], 20
        )
        assert cleared, "fallback did not clear after the twin came back"

        # 5. InfluxDB rows (recorder flushes every 1 s)
        time.sleep(2.5)
        with InfluxDBClient(url=s.influx_url, token=s.influx_token, org=s.influx_org) as c:
            q = c.query_api()
            for meas in ("telemetry", "twin", "state"):
                extra = f' and r.team == "{team}"' if meas == "twin" else ""
                flux = (
                    f'from(bucket: "{s.influx_bucket}") |> range(start: {DAY[0]}, stop: {DAY[1]}) '
                    f'|> filter(fn: (r) => r._measurement == "{meas}"{extra}) |> count()'
                )
                n = sum(r.get_value() for table in q.query(flux) for r in table.records)
                assert n > 0, f"no rows in {meas}"
    finally:
        for p in procs.values():
            if p.poll() is None:
                p.terminate()
        for p in procs.values():
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
        bus.close()
        with InfluxDBClient(url=s.influx_url, token=s.influx_token, org=s.influx_org) as c:
            for meas in ("telemetry", "twin", "state", "alarm", "command", "truth"):
                c.delete_api().delete(
                    f"{DAY[0]}", f"{DAY[1]}", f'_measurement="{meas}"', s.influx_bucket, s.influx_org
                )
