"""`ghdt-twin`: runs the digital twin engine on MQTT.

Why: this is the live twin process. It listens to the greenhouse (telemetry, state) and to what-if
requests, feeds them to `TwinEngine`, and publishes `twin/predict`, twin commands on `cmd`, alarms and
what-if results. MQTT callbacks only queue messages; one worker thread handles them in order, so the
engine never runs concurrently with itself. A watchdog raises DEVICE_OFFLINE (once per outage) when no
telemetry arrives for 30 s of wall time. `twin/status` is retained, with a last-will "offline" message,
so dashboards know whether the twin is alive.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import queue
import signal
import threading
import time

from ghdt import __version__
from ghdt.common.mqttio import connect, publish_json
from ghdt.common.schemas import validate
from ghdt.common.settings import Settings
from ghdt.common.topics import Topics
from ghdt.twin.engine import TwinEngine
from ghdt.twin.model import PARAMS_PATH

log = logging.getLogger("ghdt.twin")
DEV = "ghdt-twin"


def _no_nan(token: str) -> None:
    """`json.loads` accepts NaN/Infinity, which would poison the Kalman filter for good."""
    raise ValueError(f"{token} is not valid JSON")


def _fmt(x: float | None) -> str:
    return "-" if x is None else f"{x:.2f}"


class TwinService:
    """MQTT wrapper around one `TwinEngine`."""

    def __init__(self, settings: Settings, params_path: str) -> None:
        self.settings = settings
        self.topics = Topics(settings.team_id)
        self.engine = TwinEngine(params_path)
        self.inbox: queue.Queue[tuple[str, bytes]] = queue.Queue()
        self.stop_event = threading.Event()
        self.last_rx_wall: float | None = None
        self.offline_sent = False
        self.offline_s = float(self.engine.cfg["controller"]["alarms"]["device_offline_s"])
        self.client = None

    # ------------------------------------------------------------------ MQTT
    def start(self) -> None:
        """Connect (LWT on twin/status), subscribe and announce online."""
        t = self.topics
        lwt = {"v": 1, "ts": int(time.time() * 1000), "online": False, "dev": DEV, "fw": __version__}
        self.client = connect(
            self.settings, f"ghdt-twin-{self.settings.team_id}-{os.getpid()}", t.twin_status, lwt
        )
        subs = [(t.telemetry, 0), (t.state, 1), (t.whatif_req, 1)]

        def on_connect(c, _u, _f, rc, _p):  # noqa: ANN001
            log.info("connected (%s); subscribing %s", rc, [s for s, _ in subs])
            c.subscribe(subs)
            online = {"v": 1, "ts": int(time.time() * 1000), "online": True, "dev": DEV, "fw": __version__}
            publish_json(c, t.twin_status, online, qos=1, retain=True, validate_as="status")

        def on_message(_c, _u, msg):  # noqa: ANN001
            self.inbox.put((msg.topic, msg.payload))

        self.client.on_connect = on_connect
        self.client.on_message = on_message

    def stop(self) -> None:
        """Publish offline and disconnect."""
        self.stop_event.set()

    def _pub(self, topic: str, payload: dict, qos: int = 0) -> None:
        if self.client is not None:
            publish_json(self.client, topic, payload, qos=qos)

    # ------------------------------------------------------------------ handling
    def handle(self, topic: str, raw: bytes) -> None:
        """Process one message (called on the worker thread)."""
        try:
            msg = json.loads(raw, parse_constant=_no_nan)
        except (ValueError, UnicodeDecodeError):
            log.warning("dropping non-JSON message on %s", topic)
            return
        if not isinstance(msg, dict):
            return
        t = self.topics
        try:
            if topic == t.telemetry:
                validate("telemetry", msg)  # e.g. a missing soil value would read as 0 % and start the pump
                self.last_rx_wall = time.monotonic()
                self.offline_sent = False
                predict, cmds, alarms = self.engine.on_telemetry(msg)
                if predict is None:
                    return
                self._pub(t.predict, predict)
                for c in cmds:
                    self._pub(t.cmd, c, qos=1)
                for a in alarms:
                    self._pub(t.alarm, a, qos=1)
                log.info(
                    "T=%s est=%.2f +30m=%.2f off+30m=%.2f rmse1=%s rmse30=%s cmd=%s",
                    _fmt(predict["t_meas"]),
                    predict["t_est"],
                    predict["t_pred_h"],
                    predict["t_pred_h_off"],
                    _fmt(predict["rmse_1step"]),
                    _fmt(predict["rmse_h"]),
                    ";".join(f"{c['set']} ({c['decision']['reason']})" for c in cmds) or "-",
                )
                for a in alarms:
                    log.warning("alarm %s: %s", a["code"], a["msg"])
            elif topic == t.state:
                self.engine.on_state(msg)
            elif topic == t.whatif_req:
                validate("whatif_req", msg)
                res = self.engine.whatif(msg)
                self._pub(t.whatif_res, res, qos=1)
                log.info(
                    "what-if %s: end %.2f (baseline %.2f)", res["id"], res["t_end"], res["baseline_t_end"]
                )
        except (KeyError, TypeError, ValueError) as exc:  # bad payload must not kill the twin
            log.warning("ignored message on %s: %s", topic, exc)

    def watchdog_tick(self) -> None:
        """Send DEVICE_OFFLINE once if telemetry stopped for `device_offline_s` wall seconds."""
        if self.last_rx_wall is None or self.offline_sent:
            return
        silent = time.monotonic() - self.last_rx_wall
        if silent >= self.offline_s:
            last_ts = self.engine.last_ts or int(time.time() * 1000)
            alarm = {
                "v": 1,
                "ts": int(last_ts + silent * 1000),
                "src": "twin",
                "code": "DEVICE_OFFLINE",
                "severity": "crit",
                "value": round(silent, 1),
                "msg": f"no telemetry for {silent:.0f} s",
            }
            publish_json(self.client, self.topics.alarm, alarm, qos=1, validate_as="alarm")
            log.warning("alarm DEVICE_OFFLINE: %s", alarm["msg"])
            self.offline_sent = True

    def run(self, duration_s: float | None = None) -> None:
        """Worker loop until stopped (or `duration_s` wall seconds)."""
        end = None if duration_s is None else time.monotonic() + duration_s
        next_wd = time.monotonic() + 1.0
        while not self.stop_event.is_set() and (end is None or time.monotonic() < end):
            try:
                topic, raw = self.inbox.get(timeout=0.2)
                self.handle(topic, raw)
            except queue.Empty:
                pass
            if time.monotonic() >= next_wd:
                self.watchdog_tick()
                next_wd = time.monotonic() + 1.0
        if self.client is not None:
            off = {"v": 1, "ts": int(time.time() * 1000), "online": False, "dev": DEV, "fw": __version__}
            publish_json(self.client, self.topics.twin_status, off, qos=1, retain=True).wait_for_publish(2)
            self.client.loop_stop()
            self.client.disconnect()


def main(argv: list[str] | None = None) -> None:
    """Entry point for the `ghdt-twin` console script."""
    p = argparse.ArgumentParser(prog="ghdt-twin", description=__doc__.splitlines()[0])
    p.add_argument("--params", default=str(PARAMS_PATH), help="twin params.json")
    p.add_argument("--log-level", default="INFO")
    p.add_argument("--duration-s", type=float, default=None, help="stop after this many wall seconds")
    args = p.parse_args(argv)
    logging.basicConfig(
        level=args.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    svc = TwinService(Settings.load(), args.params)
    signal.signal(signal.SIGINT, lambda *_: svc.stop())
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, lambda *_: svc.stop())
    svc.start()
    svc.run(args.duration_s)


if __name__ == "__main__":
    main()
