"""Node-RED integration (T09). Needs `make up` (with the generated flows deployed); skipped unless GHDT_INT=1.

Checks: the running flow has exactly our nodes, the dashboard is served, telemetry and state messages
(which update the dashboard controls) never make Node-RED publish a command by themselves. Clicking a
widget is checked manually (nodered/README.md).
"""

from __future__ import annotations

import json
import os
import time
import urllib.request
from pathlib import Path

import pytest

pytestmark = pytest.mark.skipif(os.environ.get("GHDT_INT") != "1", reason="set GHDT_INT=1 after `make up`")

ROOT = Path(__file__).resolve().parents[2]
BASE = "http://localhost:1880"


def get(path: str, headers: dict | None = None) -> tuple[int, bytes]:
    req = urllib.request.Request(BASE + path, headers=headers or {})
    with urllib.request.urlopen(req, timeout=10) as r:
        return r.status, r.read()


def test_flows_deployed_and_dashboard_served():
    expected = json.loads((ROOT / "nodered" / "flows.json").read_text(encoding="utf-8"))
    status, body = get("/flows", {"Node-RED-API-Version": "v1"})
    assert status == 200
    deployed = json.loads(body)
    assert {n["id"] for n in deployed} == {n["id"] for n in expected}
    for page in ("/dashboard", "/dashboard/live", "/dashboard/what-if"):
        assert get(page)[0] == 200


def test_no_command_echo_from_feedback():
    import paho.mqtt.client as mqtt

    from ghdt.common.settings import Settings
    from ghdt.common.topics import Topics

    s = Settings.load()
    t = Topics(s.team_id)
    seen: list[dict] = []
    sub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    sub.on_message = lambda _c, _u, m: seen.append(json.loads(m.payload))
    sub.connect(s.mqtt_host, s.mqtt_port)
    sub.subscribe(t.cmd, qos=1)
    sub.loop_start()
    time.sleep(0.5)
    tel = json.loads((ROOT / "contracts" / "examples" / "telemetry.json").read_text(encoding="utf-8"))
    state = json.loads((ROOT / "contracts" / "examples" / "state.json").read_text(encoding="utf-8"))
    now = int(time.time() * 1000)
    # dev "gh-int-test" keeps these out of anything real; not retained
    sub.publish(t.telemetry, json.dumps({**tel, "dev": "gh-int-test", "ts": now}), qos=1).wait_for_publish(5)
    sub.publish(t.state, json.dumps({**state, "dev": "gh-int-test", "ts": now}), qos=1).wait_for_publish(5)
    time.sleep(3)
    sub.loop_stop()
    sub.disconnect()
    assert [c for c in seen if c.get("src") == "dashboard"] == []
    _forget_test_points(s)


def _forget_test_points(s) -> None:  # noqa: ANN001
    """Best effort: remove the fake telemetry the recorder may have stored, so dashboards stay clean."""
    try:
        from influxdb_client import InfluxDBClient

        time.sleep(1.5)
        with InfluxDBClient(url=s.influx_url, token=s.influx_token, org=s.influx_org) as c:
            c.delete_api().delete(
                "1970-01-01T00:00:00Z",
                "2100-01-01T00:00:00Z",
                '_measurement="telemetry" AND dev="gh-int-test"',
                s.influx_bucket,
                s.influx_org,
            )
    except Exception:  # noqa: BLE001 - cleanup must never fail the test
        pass
