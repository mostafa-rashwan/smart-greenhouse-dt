"""Offline tests of the ghdt-sim runtime loop (no broker needed)."""

from __future__ import annotations

import json

from ghdt.common.settings import Settings
from ghdt.edge.node import SimNode, build_parser, parse_start


def make_node(*argv: str) -> SimNode:
    s = Settings.load(None)
    args = build_parser(s).parse_args(["--offline", "--speed", "0", *argv])
    return SimNode(args, s)


def test_edge_node_parse_start() -> None:
    assert parse_start("2026-06-15T06:00:00Z") == 1_781_503_200_000


def test_edge_node_offline_counts() -> None:
    node = make_node("--duration-s", "600")
    counts = node.run()
    assert counts["telemetry"] == 120
    assert node.counts["state"] >= 1


def test_edge_node_dashboard_command_goes_manual() -> None:
    node = make_node("--duration-s", "10")
    node.run()
    body = {"v": 1, "id": "dash-1", "src": "dashboard", "ts": node.plant.now_ms, "set": {"fan": 1}}
    node.inbox.put((node.topics.cmd, json.dumps(body).encode()))
    node.args.duration_s = 5
    node.run()
    assert node.edge is not None
    assert node.edge.mode == "manual" and node.edge.actuators.fan == 1


def test_edge_node_heartbeat_and_garbage() -> None:
    node = make_node("--duration-s", "5", "--mode", "twin")
    node.inbox.put((node.topics.predict, b'{"ts": 1781503200000}'))
    node.inbox.put((node.topics.cmd, b"not json"))
    node.run()
    assert node.edge is not None and node.edge.last_twin_ts is not None


def test_edge_node_external_uses_state_act() -> None:
    node = make_node("--duration-s", "10", "--edge", "external")
    node.inbox.put((node.topics.state, b'{"act": {"fan": 1, "heater": 0, "pump": 0, "grow": 50}}'))
    counts = node.run()
    assert node.edge is None
    assert node.external_act.fan == 1 and node.external_act.grow == 50
    assert counts["env"] == 2
