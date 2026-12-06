"""Infrastructure smoke test (T05). Needs `make up`; skipped unless GHDT_INT=1.

Checks: MQTT publish/subscribe round trip, InfluxDB healthy with the bucket, Grafana datasource
`influx-gh` healthy, Node-RED serving (and /dashboard once flows exist).
"""

from __future__ import annotations

import base64
import json
import os
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("GHDT_INT") != "1", reason="set GHDT_INT=1 after `make up`")

ROOT = Path(__file__).resolve().parents[2]


def http(url: str, auth: tuple[str, str] | None = None, timeout: float = 10) -> tuple[int, str]:
    req = urllib.request.Request(url)
    if auth:
        token = base64.b64encode(f"{auth[0]}:{auth[1]}".encode()).decode()
        req.add_header("Authorization", f"Basic {token}")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, r.read().decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")


@pytest.fixture(scope="module")
def settings():
    from ghdt.common.settings import Settings

    return Settings.load(ROOT / ".env")


def test_infra_mqtt_round_trip(settings) -> None:
    import paho.mqtt.client as mqtt

    topic = f"course/{settings.team_id}/greenhouse/test/infra"
    got = threading.Event()
    sub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="ghdt-infra-sub")
    sub.on_message = lambda _c, _u, m: got.set() if json.loads(m.payload)["n"] == 42 else None
    sub.connect(settings.mqtt_host, settings.mqtt_port)
    sub.subscribe(topic, qos=1)
    sub.loop_start()
    time.sleep(0.5)
    pub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id="ghdt-infra-pub")
    pub.connect(settings.mqtt_host, settings.mqtt_port)
    pub.loop_start()
    pub.publish(topic, json.dumps({"n": 42}), qos=1).wait_for_publish(5)
    try:
        assert got.wait(5), "message not received"
    finally:
        for c in (pub, sub):
            c.loop_stop()
            c.disconnect()


def test_infra_influx_health_and_bucket(settings) -> None:
    status, body = http(f"{settings.influx_url}/health")
    assert status == 200 and json.loads(body)["status"] == "pass"
    from influxdb_client import InfluxDBClient

    with InfluxDBClient(url=settings.influx_url, token=settings.influx_token, org=settings.influx_org) as c:
        assert c.buckets_api().find_bucket_by_name(settings.influx_bucket) is not None


def test_infra_grafana_datasource(settings) -> None:
    status, _ = http("http://localhost:3000/api/health")
    assert status == 200
    status, body = http("http://localhost:3000/api/datasources/uid/influx-gh/health", auth=("admin", "admin"))
    assert status == 200, body
    assert json.loads(body)["status"] == "OK"


def test_infra_nodered() -> None:
    status, _ = http("http://localhost:1880/")
    assert status == 200
    flows = json.loads((ROOT / "nodered/flows.json").read_text(encoding="utf-8"))
    if flows:
        status, _ = http("http://localhost:1880/dashboard")
        assert status == 200
