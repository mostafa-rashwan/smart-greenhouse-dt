"""Thin helpers around paho-mqtt 2.x (VERSION2 callbacks).

Why: every service connects the same way (last-will message, auto-reconnect, background
network loop) and publishes JSON the same way (optionally schema-validated first).
"""

from __future__ import annotations

import json
import logging

import paho.mqtt.client as mqtt

from ghdt.common.schemas import validate
from ghdt.common.settings import Settings

log = logging.getLogger(__name__)


def connect(
    settings: Settings,
    client_id: str,
    lwt_topic: str | None = None,
    lwt_payload: dict | None = None,
) -> mqtt.Client:
    """Create a client, set the optional retained LWT, connect async and start the loop."""
    client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id)
    if lwt_topic is not None:
        client.will_set(lwt_topic, json.dumps(lwt_payload or {}), qos=1, retain=True)
    client.reconnect_delay_set(min_delay=1, max_delay=10)

    def _on_connect(_c, _u, _flags, reason_code, _props):  # noqa: ANN001
        log.info("mqtt connected to %s:%s (%s)", settings.mqtt_host, settings.mqtt_port, reason_code)

    def _on_disconnect(_c, _u, _flags, reason_code, _props):  # noqa: ANN001
        log.warning("mqtt disconnected (%s), will reconnect", reason_code)

    client.on_connect = _on_connect
    client.on_disconnect = _on_disconnect
    client.connect_async(settings.mqtt_host, settings.mqtt_port, keepalive=30)
    client.loop_start()
    return client


def publish_json(
    client: mqtt.Client,
    topic: str,
    payload: dict,
    qos: int = 0,
    retain: bool = False,
    validate_as: str | None = None,
) -> mqtt.MQTTMessageInfo:
    """Serialize `payload` compactly and publish it; validate against a schema first if asked."""
    if validate_as is not None:
        validate(validate_as, payload)
    return client.publish(topic, json.dumps(payload, separators=(",", ":")), qos=qos, retain=retain)
