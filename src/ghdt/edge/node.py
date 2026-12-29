"""`ghdt-sim`: runs the virtual greenhouse (truth plant) and, optionally, the Python edge over MQTT.

Why: this process stands in for the physical side of the project.
  - `--edge python` (mode A): plant + Python ESP32 logic in one process. Publishes telemetry,
    alarms, state, status and sim/truth; obeys `cmd`; uses `twin/predict` as the watchdog heartbeat.
  - `--edge external` (mode B): plant only. Publishes the raw sensor values on `sim/env` for the Wokwi
    firmware, and drives the plant with the actuators from the firmware's `state`.
The simulation advances in 1-s steps of *sim time*; `--speed` sets how fast that runs against the wall
clock (0 = as fast as possible). MQTT messages are queued by the network thread and handled on the
simulation thread, so the edge logic never runs concurrently with itself.
"""

from __future__ import annotations

import argparse
import json
import logging
import os
import queue
import signal
import sys
import time
from datetime import UTC, datetime

from ghdt import __version__
from ghdt.common.clock import SimClock
from ghdt.common.interfaces import Actuators
from ghdt.common.settings import Settings
from ghdt.common.topics import Topics
from ghdt.edge.logic import EdgeLogic
from ghdt.plant.plant import Plant

log = logging.getLogger("ghdt.sim")
SAMPLE_EVERY_S = 5
SCENARIOS = {"default": {}, "dry_soil": {"soil_dry_multiplier": 10.0}}


def parse_start(text: str) -> int:
    """ISO-8601 time (e.g. 2026-06-15T06:00:00Z) or `now` (current UTC time) to epoch ms."""
    if text.strip().lower() == "now":
        return int(time.time() * 1000)
    dt = datetime.fromisoformat(text.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    return int(dt.timestamp() * 1000)


def build_parser(s: Settings) -> argparse.ArgumentParser:
    """CLI definition (defaults come from `.env`)."""
    p = argparse.ArgumentParser(prog="ghdt-sim", description=__doc__.splitlines()[0])
    p.add_argument("--speed", type=float, default=s.sim_speed, help="sim seconds per wall second (0 = max)")
    p.add_argument("--seed", type=int, default=s.sim_seed)
    p.add_argument("--start", default=s.sim_start, help="sim start time, ISO-8601 UTC or `now`")
    p.add_argument("--edge", choices=["python", "external"], default="python")
    p.add_argument(
        "--duration-s", type=float, default=0,
        help="wall seconds to run (sim time = duration x speed; --speed 0: sim seconds; 0 = forever)",
    )
    p.add_argument("--scenario", choices=sorted(SCENARIOS), default="default")
    p.add_argument("--mode", choices=["manual", "rule", "twin"], default="rule", help="edge boot mode")
    p.add_argument("--offline", action="store_true", help="no MQTT; just run and print a summary")
    p.add_argument("--log-level", default="INFO")
    return p


class SimNode:
    """Owns the plant, the optional edge, the clock and the MQTT client."""

    def __init__(self, args: argparse.Namespace, settings: Settings) -> None:
        self.args = args
        self.settings = settings
        self.topics = Topics(settings.team_id)
        self.validate = os.environ.get("GHDT_VALIDATE", "1") != "0"
        start_ms = parse_start(args.start)
        self.plant = Plant(args.seed, start_ms, overrides=SCENARIOS[args.scenario])
        self.clock = SimClock(start_ms, args.speed)
        self.edge = EdgeLogic(mode=args.mode) if args.edge == "python" else None
        self.external_act = Actuators()
        self.inbox: queue.Queue[tuple[str, bytes]] = queue.Queue()
        self.client = None
        self.counts = {"telemetry": 0, "alarm": 0, "state": 0, "cmd": 0, "env": 0}
        self._stop = False

    # ----- MQTT ---------------------------------------------------------------------------
    def _subscriptions(self) -> list[tuple[str, int]]:
        t = self.topics
        if self.edge is not None:
            return [(t.cmd, 1), (t.predict, 0)]
        return [(t.state, 1)]

    def connect(self) -> None:
        """Connect to the broker (with status LWT for the Python edge) and subscribe."""
        from ghdt.common.mqttio import connect

        t = self.topics
        dev = self.edge.dev if self.edge else "gh-plant"
        lwt = {"v": 1, "ts": self.clock.now_ms(), "online": False, "dev": dev, "fw": __version__}
        client_id = f"ghdt-sim-{self.settings.team_id}-{os.getpid()}"
        self.client = connect(self.settings, client_id, t.status if self.edge else None, lwt)

        def on_connect(c, _u, _f, rc, _p):  # noqa: ANN001
            log.info("connected (%s); subscribing %s", rc, [s for s, _ in self._subscriptions()])
            c.subscribe(self._subscriptions())
            if self.edge is not None:  # on every reconnect too: the broker has published our last will
                online = {"v": 1, "ts": self.clock.now_ms(), "online": True, "dev": dev, "fw": __version__}
                self.publish(t.status, online, "status", qos=1, retain=True)

        def on_message(_c, _u, msg):  # noqa: ANN001
            self.inbox.put((msg.topic, msg.payload))

        self.client.on_connect = on_connect
        self.client.on_message = on_message
        deadline = time.monotonic() + 10
        while not self.client.is_connected() and time.monotonic() < deadline:
            time.sleep(0.05)
        if not self.client.is_connected():
            raise SystemExit(f"cannot reach MQTT broker {self.settings.mqtt_host}:{self.settings.mqtt_port}")
        self.client.subscribe(self._subscriptions())  # in case we connected before on_connect was set

    def publish(self, topic: str, payload: dict, schema: str, qos: int = 0, retain: bool = False) -> None:
        """Validate (unless GHDT_VALIDATE=0) and publish; no-op when offline."""
        if self.validate:
            from ghdt.common.schemas import validate

            validate(schema, payload)
        if self.client is not None:
            self.client.publish(topic, json.dumps(payload, separators=(",", ":")), qos=qos, retain=retain)

    # ----- simulation ---------------------------------------------------------------------
    def _handle_inbox(self, timeout: float | None = None) -> None:
        """Handle queued messages; with `timeout`, also wait up to that long (wall s) for new ones."""
        deadline = None if timeout is None else time.monotonic() + timeout
        while True:
            try:
                if deadline is None:
                    topic, raw = self.inbox.get_nowait()
                else:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return
                    topic, raw = self.inbox.get(timeout=remaining)
            except queue.Empty:
                return
            try:
                msg = json.loads(raw)
            except (ValueError, UnicodeDecodeError):
                log.warning("dropping non-JSON message on %s", topic)
                continue
            if not isinstance(msg, dict):
                continue
            now = self.plant.now_ms
            if self.edge is not None and topic == self.topics.cmd:
                self.counts["cmd"] += 1
                state = self.edge.on_command(now, msg)
                log.info("cmd %s -> accepted=%s reason=%s", msg.get("id"), state["last_cmd"]["accepted"],
                         state["last_cmd"]["reason"])
                self._publish_state(state)
            elif self.edge is not None and topic == self.topics.predict:
                ts = msg.get("ts")
                if isinstance(ts, int):
                    self.edge.on_twin_heartbeat(ts)
            elif self.edge is None and topic == self.topics.state:
                act = msg.get("act") or {}
                self.external_act = Actuators(
                    int(act.get("fan", 0)), int(act.get("heater", 0)),
                    int(act.get("pump", 0)), int(act.get("grow", 0)),
                )

    def _publish_state(self, state: dict) -> None:
        self.counts["state"] += 1
        self.publish(self.topics.state, state, "state", qos=1, retain=True)

    def _sample(self) -> None:
        t = self.topics
        reading = self.plant.read_sensors()
        if self.edge is not None:
            telemetry, alarms = self.edge.on_sample(reading)
            self.publish(t.telemetry, telemetry, "telemetry")
            self.counts["telemetry"] += 1
            for a in alarms:
                log.warning("alarm %s: %s", a["code"], a["msg"])
                self.publish(t.alarm, a, "alarm", qos=1)
                self.counts["alarm"] += 1
        else:
            self.publish(t.sim_env, {"v": 1, **self.plant.env(reading)}, "sim_env")
            self.counts["env"] += 1
        self.publish(t.sim_truth, {"v": 1, **self.plant.truth()}, "sim_truth")

    def run(self) -> dict:
        """Run for `--duration-s` (see CLI help) or until Ctrl-C; return message counts."""
        dur, speed = self.args.duration_s, self.args.speed
        steps = int(round(dur * speed if speed > 0 else dur)) if dur > 0 else None
        i = 0
        last_log = wall0 = time.monotonic()
        while not self._stop and (steps is None or i < steps):
            self._handle_inbox()
            act = self.edge.actuators if self.edge is not None else self.external_act
            self.plant.step(1.0, act)
            i += 1
            if i % SAMPLE_EVERY_S == 0:
                self._sample()
            if self.edge is not None:
                state = self.edge.pop_state_if_due(self.plant.now_ms)
                if state is not None:
                    self._publish_state(state)
            # Wait for the next step's wall deadline while handling commands as they arrive (like the
            # ESP32's MQTT callback), instead of only once per step (T10 latency fix).
            self.clock.advance(1.0)
            if speed > 0:
                self._handle_inbox(timeout=wall0 + i / speed - time.monotonic())
            if time.monotonic() - last_log > 10:
                last_log = time.monotonic()
                tr = self.plant.truth()
                log.info("sim %s  T_a=%.2f soil=%.1f act=%s", datetime.fromtimestamp(tr["ts"] / 1000, UTC)
                         .strftime("%m-%d %H:%M:%S"), tr["T_a"], tr["soil"], act.as_dict())
        return self.counts

    def stop(self) -> None:
        """Ask the loop to finish its current step."""
        self._stop = True

    def close(self) -> None:
        """Publish `online: false` (Python edge) and disconnect."""
        if self.client is None:
            return
        if self.edge is not None:
            off = {"v": 1, "ts": self.plant.now_ms, "online": False, "dev": self.edge.dev, "fw": __version__}
            self.publish(self.topics.status, off, "status", qos=1, retain=True)
        time.sleep(0.2)
        self.client.loop_stop()
        self.client.disconnect()


def main(argv: list[str] | None = None) -> None:
    """Entry point for the `ghdt-sim` console script."""
    settings = Settings.load()
    args = build_parser(settings).parse_args(argv)
    fmt = "%(asctime)s %(levelname)s %(name)s: %(message)s"
    logging.basicConfig(level=args.log_level.upper(), format=fmt)
    node = SimNode(args, settings)
    signal.signal(signal.SIGINT, lambda *_: node.stop())
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, lambda *_: node.stop())
    if not args.offline:
        node.connect()
    log.info("ghdt-sim team=%s edge=%s speed=%s seed=%s scenario=%s", settings.team_id, args.edge,
             args.speed, args.seed, args.scenario)
    try:
        counts = node.run()
    finally:
        node.close()
    log.info("done: %s", counts)
    print(json.dumps(counts))
    sys.exit(0)


if __name__ == "__main__":
    main()
