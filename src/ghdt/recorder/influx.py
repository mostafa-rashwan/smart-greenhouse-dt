"""Map MQTT payloads to InfluxDB points (contract 5.7 / contracts/influx.md).

Why: Grafana plots what is in InfluxDB, so every payload must land in the agreed measurement with the
agreed tags and fields. Rules: point time = message `ts` in ms; null values are skipped (never written
as 0); actuators and booleans are integers 0/1; continuous values are always floats so a field never
changes type between writes (InfluxDB rejects that).
"""

from __future__ import annotations

import json

from influxdb_client import Point, WritePrecision

TEL_FLOAT = ("temp", "hum", "soil", "lux", "t_out", "h_out")
TWIN_FLOAT = (
    "t_meas",
    "t_est",
    "t_pred_1step",
    "t_pred_h",
    "t_pred_h_off",
    "t_pred_h_for_now",
    "rmse_1step",
    "rmse_h",
)
TRUTH_FLOAT = ("T_a", "T_m", "rh", "soil", "S", "T_out")
ACT_INT = ("fan", "heater", "pump", "grow")

# topic suffix after `course/<team>/greenhouse/` -> measurement
SUFFIX = {
    "telemetry": "telemetry",
    "twin/predict": "twin",
    "cmd": "command",
    "state": "state",
    "alarm": "alarm",
    "sim/truth": "truth",
}


def _floats(pt: Point, msg: dict, keys: tuple[str, ...]) -> None:
    for k in keys:
        v = msg.get(k)
        if v is not None:
            pt.field(k, float(v))


def _ints(pt: Point, src: dict, keys: tuple[str, ...]) -> None:
    for k in keys:
        v = src.get(k)
        if v is not None:
            pt.field(k, int(v))


def _bool(pt: Point, name: str, v: object) -> None:
    if v is not None:
        pt.field(name, int(bool(v)))


def to_point(measurement: str, msg: dict, team: str) -> Point | None:
    """Build the point for one payload; None if the payload has nothing to write."""
    if not isinstance(msg.get("ts"), int):
        raise ValueError("payload has no integer ts")
    pt = Point(measurement).time(msg["ts"], WritePrecision.MS)
    if measurement == "telemetry":
        for tag in ("dev", "src", "mode"):
            if msg.get(tag) is not None:
                pt.tag(tag, str(msg[tag]))
        _floats(pt, msg, TEL_FLOAT)
        _ints(pt, msg, ("soil_raw",))
        _ints(pt, msg.get("act") or {}, ACT_INT)
        _bool(pt, "fallback", msg.get("fallback"))
    elif measurement == "twin":
        pt.tag("team", team)
        _floats(pt, msg, TWIN_FLOAT)
    elif measurement == "command":
        pt.tag("src", str(msg.get("src", "unknown")))
        pt.field("id", str(msg.get("id", "")))
        pt.field("payload", json.dumps(msg, separators=(",", ":")))
    elif measurement == "state":
        if msg.get("mode") is not None:
            pt.tag("mode", str(msg["mode"]))
        _ints(pt, msg.get("act") or {}, ACT_INT)
        _bool(pt, "fallback", msg.get("fallback"))
        last = msg.get("last_cmd")
        if last:
            _bool(pt, "accepted", last.get("accepted"))
    elif measurement == "alarm":
        for tag in ("code", "severity", "src"):
            pt.tag(tag, str(msg.get(tag, "")))
        if msg.get("value") is not None:
            pt.field("value", float(msg["value"]))
        pt.field("msg", str(msg.get("msg", "")))
    elif measurement == "truth":
        _floats(pt, msg, TRUTH_FLOAT)
    else:
        raise ValueError(f"unknown measurement {measurement}")
    return pt if pt._fields else None


def measurement_for(topic: str, prefix: str) -> str | None:
    """Return the measurement for a full topic, or None if the topic is not recorded in InfluxDB."""
    if not topic.startswith(prefix + "/"):
        return None
    return SUFFIX.get(topic[len(prefix) + 1 :])


class InfluxSink:
    """Batching writer (flush every 1 s)."""

    def __init__(self, url: str, token: str, org: str, bucket: str) -> None:
        from influxdb_client import InfluxDBClient
        from influxdb_client.client.write_api import WriteOptions

        self.bucket, self.org = bucket, org
        self.client = InfluxDBClient(url=url, token=token, org=org)
        self.write_api = self.client.write_api(
            write_options=WriteOptions(
                batch_size=500, flush_interval=1000, jitter_interval=0, retry_interval=2000
            )
        )

    def write(self, pt: Point) -> None:
        """Queue one point."""
        self.write_api.write(bucket=self.bucket, org=self.org, record=pt, write_precision=WritePrecision.MS)

    def close(self) -> None:
        """Flush and close."""
        self.write_api.close()
        self.client.close()
