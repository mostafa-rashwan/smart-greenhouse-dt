"""`ghdt-recorder`: records every greenhouse MQTT message to InfluxDB and to CSV files.

Why: the dashboards (Grafana) and the report need history. The recorder subscribes to the whole team
prefix `course/<team>/greenhouse/#`, routes each message by its topic suffix to an InfluxDB measurement
(contract 5.7) and appends it to a per-run CSV. A bad payload is logged and counted, never fatal.
`--no-influx` keeps CSV only (useful without Docker).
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
from collections import Counter

from ghdt.common.mqttio import connect
from ghdt.common.settings import Settings
from ghdt.common.topics import Topics
from ghdt.recorder.csvlog import CsvLog
from ghdt.recorder.influx import InfluxSink, measurement_for, to_point

log = logging.getLogger("ghdt.recorder")


class Recorder:
    """Routes messages to the Influx sink (optional) and the CSV log."""

    def __init__(self, settings: Settings, influx: InfluxSink | None, csvlog: CsvLog | None) -> None:
        self.settings = settings
        self.topics = Topics(settings.team_id)
        self.known_topics = set(self.topics.all().values())
        self.influx = influx
        self.csv = csvlog
        self.counts: Counter[str] = Counter()

    def handle(self, topic: str, raw: bytes) -> None:
        """Record one message; errors are counted under `bad`."""
        if topic not in self.known_topics:  # the subscription is a wildcard and topics become file names
            self.counts["unknown topic"] += 1
            return
        prefix = self.topics.prefix
        suffix = topic[len(prefix) + 1 :]
        try:
            msg = json.loads(raw)
            if not isinstance(msg, dict):
                raise ValueError("payload is not a JSON object")
            if self.csv is not None:
                self.csv.write(suffix, msg)
            meas = measurement_for(topic, prefix)
            if meas is not None and self.influx is not None:
                pt = to_point(meas, msg, self.settings.team_id)
                if pt is not None:
                    self.influx.write(pt)
            self.counts[suffix] += 1
        except (ValueError, TypeError, KeyError, UnicodeDecodeError) as exc:
            self.counts["bad"] += 1
            log.warning("bad payload on %s: %s", topic, exc)


def main(argv: list[str] | None = None) -> None:
    """Entry point for the `ghdt-recorder` console script."""
    p = argparse.ArgumentParser(prog="ghdt-recorder", description=__doc__.splitlines()[0])
    p.add_argument("--no-influx", action="store_true", help="CSV only")
    p.add_argument("--no-csv", action="store_true", help="InfluxDB only")
    p.add_argument("--duration-s", type=float, default=None, help="stop after this many wall seconds")
    p.add_argument("--log-level", default="INFO")
    args = p.parse_args(argv)
    logging.basicConfig(
        level=args.log_level.upper(), format="%(asctime)s %(levelname)s %(name)s: %(message)s"
    )
    s = Settings.load()
    influx = (
        None if args.no_influx else InfluxSink(s.influx_url, s.influx_token, s.influx_org, s.influx_bucket)
    )
    csvlog = None if args.no_csv else CsvLog()
    rec = Recorder(s, influx, csvlog)
    inbox: queue.Queue[tuple[str, bytes]] = queue.Queue()
    stop = threading.Event()
    signal.signal(signal.SIGINT, lambda *_: stop.set())
    if hasattr(signal, "SIGTERM"):
        signal.signal(signal.SIGTERM, lambda *_: stop.set())

    client = connect(s, f"ghdt-recorder-{s.team_id}-{os.getpid()}")
    sub = f"{rec.topics.prefix}/#"

    def on_connect(c, _u, _f, rc, _p):  # noqa: ANN001
        log.info("connected (%s); subscribing %s", rc, sub)
        c.subscribe(sub, qos=1)

    client.on_connect = on_connect
    client.on_message = lambda _c, _u, m: inbox.put((m.topic, m.payload))
    log.info("recording to %s%s", "InfluxDB + " if influx else "", csvlog.dir if csvlog else "(no CSV)")
    end = None if args.duration_s is None else time.monotonic() + args.duration_s
    next_report = time.monotonic() + 30
    while not stop.is_set() and (end is None or time.monotonic() < end):
        try:
            rec.handle(*inbox.get(timeout=0.5))
        except queue.Empty:
            pass
        if time.monotonic() >= next_report:
            if csvlog:
                csvlog.flush()
            log.info("recorded %s", dict(rec.counts))
            next_report = time.monotonic() + 30
    client.loop_stop()
    client.disconnect()
    if influx:
        influx.close()
    if csvlog:
        csvlog.close()
    log.info("done: %s", dict(rec.counts))


if __name__ == "__main__":
    main()
