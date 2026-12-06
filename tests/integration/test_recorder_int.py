"""Recorder integration (T08). Needs `make up`; skipped unless GHDT_INT=1.

Starts the recorder in-process, publishes 20 telemetry + 20 predict messages on a unique test team,
then checks the rows in InfluxDB with Flux, and that Grafana serves the dashboard `greenhouse-dt`.
"""

from __future__ import annotations

import base64
import json
import os
import threading
import time
import urllib.request
import uuid
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("GHDT_INT") != "1", reason="set GHDT_INT=1 after `make up`")

ROOT = Path(__file__).resolve().parents[2]
EX = ROOT / "contracts" / "examples"


def test_recorder_writes_influx_and_grafana_serves_dashboard(tmp_path):
    from dataclasses import replace

    import paho.mqtt.client as mqtt
    from influxdb_client import InfluxDBClient

    from ghdt.common.settings import Settings
    from ghdt.common.topics import Topics
    from ghdt.recorder.csvlog import CsvLog
    from ghdt.recorder.influx import InfluxSink
    from ghdt.recorder.service import Recorder

    s = replace(Settings.load(), team_id=f"gh-it{uuid.uuid4().hex[:6]}")
    t = Topics(s.team_id)
    sink = InfluxSink(s.influx_url, s.influx_token, s.influx_org, s.influx_bucket)
    rec = Recorder(s, sink, CsvLog(base=tmp_path))
    got = threading.Event()

    sub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    sub.on_message = lambda _c, _u, m: (rec.handle(m.topic, m.payload), got.set())
    sub.connect(s.mqtt_host, s.mqtt_port)
    sub.subscribe(f"{t.prefix}/#", qos=1)
    sub.loop_start()
    time.sleep(0.5)

    pub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    pub.connect(s.mqtt_host, s.mqtt_port)
    pub.loop_start()
    tel = json.loads((EX / "telemetry.json").read_text(encoding="utf-8"))
    pred = json.loads((EX / "predict.json").read_text(encoding="utf-8"))
    t0 = int(time.time() * 1000) - 60_000
    for i in range(20):
        ts = t0 + i * 1000
        pub.publish(
            t.telemetry, json.dumps({**tel, "dev": s.team_id, "seq": i, "ts": ts}), qos=1
        ).wait_for_publish(5)
        pub.publish(t.predict, json.dumps({**pred, "seq": i, "ts": ts}), qos=1).wait_for_publish(5)
    deadline = time.time() + 10
    while time.time() < deadline and rec.counts["telemetry"] + rec.counts["twin/predict"] < 40:
        time.sleep(0.1)
    sub.loop_stop()
    pub.loop_stop()
    sink.close()
    assert rec.counts["telemetry"] == 20 and rec.counts["twin/predict"] == 20 and rec.counts["bad"] == 0

    with InfluxDBClient(url=s.influx_url, token=s.influx_token, org=s.influx_org) as c:
        q = (
            f'from(bucket: "{s.influx_bucket}") |> range(start: -10m) '
            f'|> filter(fn: (r) => r._measurement == "twin" and r.team == "{s.team_id}")'
            '|> filter(fn: (r) => r._field == "t_est")'
        )
        rows = [r for table in c.query_api().query(q) for r in table.records]
        assert len(rows) == 20
        q2 = (
            f'from(bucket: "{s.influx_bucket}") |> range(start: -10m) '
            f'|> filter(fn: (r) => r._measurement == "telemetry" and r.dev == "{s.team_id}")'
            '|> filter(fn: (r) => r._field == "temp")'
        )
        assert len([r for table in c.query_api().query(q2) for r in table.records]) >= 20
        # remove the test points so they never show up on the real dashboard
        start, stop = "1970-01-01T00:00:00Z", "2100-01-01T00:00:00Z"
        delete = c.delete_api()
        delete.delete(
            start, stop, f'_measurement="twin" AND team="{s.team_id}"', s.influx_bucket, s.influx_org
        )
        delete.delete(
            start, stop, f'_measurement="telemetry" AND dev="{s.team_id}"', s.influx_bucket, s.influx_org
        )

    req = urllib.request.Request("http://localhost:3000/api/dashboards/uid/greenhouse-dt")
    req.add_header("Authorization", "Basic " + base64.b64encode(b"admin:admin").decode())
    with urllib.request.urlopen(req, timeout=10) as r:
        assert r.status == 200
        assert json.loads(r.read())["dashboard"]["uid"] == "greenhouse-dt"
