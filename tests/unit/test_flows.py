"""Node-RED flows (T09): structure, topics, references, determinism, and the function-node JavaScript.

The JS tests run each function node's code in Node.js (skipped if `node` is not installed) with tiny
stand-ins for Node-RED's `flow`/`env`, and validate every command / what-if request against the contract.
"""

from __future__ import annotations

import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from ghdt.common.schemas import validate
from ghdt.common.topics import Topics

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "nodered"))
import build_flows  # noqa: E402

FLOWS = json.loads((ROOT / "nodered" / "flows.json").read_text(encoding="utf-8"))
BY_ID = {n["id"]: n for n in FLOWS}
TEAM = "gh-test01"
EX = ROOT / "contracts" / "examples"


def ex(name):
    return json.loads((EX / f"{name}.json").read_text(encoding="utf-8"))


def m(payload):
    return {"payload": payload}


def test_file_is_generated_and_deterministic():
    assert build_flows.build() == FLOWS, "flows.json is stale: run `make flows`"
    assert build_flows.build() == build_flows.build()
    assert len(BY_ID) == len(FLOWS), "duplicate ids"


def _resolve(topic: str, tab: dict) -> str:
    m = re.fullmatch(r"\$\{(\w+)\}", topic)
    assert m, f"topic must be a whole ${{VAR}}: {topic}"
    env = {e["name"]: e for e in tab["env"]}
    e = env[m.group(1)]
    assert e["type"] == "jsonata"
    return re.sub(r'"course/" & \$env\("TEAM_ID"\) & "(.*)"', rf"course/{TEAM}\1", e["value"])


def test_mqtt_topics_are_contract_topics():
    tab = next(n for n in FLOWS if n["type"] == "tab")
    contract = set(Topics(TEAM).all().values())
    t = Topics(TEAM)
    outs = {_resolve(n["topic"], tab) for n in FLOWS if n["type"] == "mqtt out"}
    ins = {_resolve(n["topic"], tab) for n in FLOWS if n["type"] == "mqtt in"}
    assert outs <= contract and ins <= contract
    assert outs == {t.cmd, t.whatif_req}
    assert {t.telemetry, t.state, t.status, t.alarm, t.predict, t.twin_status, t.whatif_res} <= ins
    assert t.sim_truth not in ins  # dashboards never show the hidden truth


def test_references_exist():
    for n in FLOWS:
        if n["type"].startswith("ui-") and "group" in n:
            g = BY_ID[n["group"]]
            assert g["type"] == "ui-group"
            assert BY_ID[g["page"]]["type"] == "ui-page"
        if n["type"] == "ui-page":
            assert BY_ID[n["ui"]]["type"] == "ui-base" and BY_ID[n["theme"]]["type"] == "ui-theme"
        if n["type"] == "ui-notification":
            assert BY_ID[n["ui"]]["type"] == "ui-base"
        if n["type"] in ("mqtt in", "mqtt out"):
            assert BY_ID[n["broker"]]["type"] == "mqtt-broker"
        for port in n.get("wires", []):
            for target in port:
                assert target in BY_ID, f"{n['id']} wires to missing {target}"
        if n["type"] == "function":
            assert len(n["wires"]) == n["outputs"]


def test_pages_and_controls_present():
    pages = {n["name"] for n in FLOWS if n["type"] == "ui-page"}
    assert pages == {"Live", "Control", "Twin", "What-if", "Alarms"}
    types = [n["type"] for n in FLOWS]
    assert types.count("ui-gauge") == 4 and types.count("ui-switch") == 5
    for n in FLOWS:
        if n["type"] in ("ui-switch", "ui-slider", "ui-dropdown"):
            assert n["passthru"] is False  # state feedback must not re-send commands


# --------------------------------------------------------------------------- JavaScript
HARNESS = r"""
const fs = require('fs');
const [code, inputs] = JSON.parse(fs.readFileSync(0, 'utf8'));
const store = {};
const flow = { get: (k) => store[k], set: (k, v) => { store[k] = v; } };
const env = { get: (k) => ({ TEAM_ID: 'gh-test01' })[k] };
const node = { warn: () => {}, error: () => {} };
const f = new Function('msg', 'flow', 'env', 'node', code);
const out = inputs.map((m) => {
  if (m.now) Date.now = () => m.now;  // tests of time limits set the clock
  return f(JSON.parse(JSON.stringify(m)), flow, env, node);
});
process.stdout.write(JSON.stringify(out));
"""


def run_js(code_key: str, inputs: list[dict]) -> list:
    if shutil.which("node") is None:
        pytest.skip("node not installed")
    func = next(
        n["func"]
        for n in FLOWS
        if n["type"] == "function" and n["func"].strip() == build_flows.JS[code_key].strip()
    )
    res = subprocess.run(
        ["node", "-e", HARNESS],
        input=json.dumps([func, inputs]),
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    return json.loads(res.stdout)


def test_js_mode_cmd_validates():
    outs = run_js("mode_cmd", [{"payload": m} for m in ("manual", "rule", "twin", "bogus")])
    for o in outs[:3]:
        validate("cmd", o["payload"])
        assert o["payload"]["src"] == "dashboard" and o["payload"]["id"].startswith("dash-")
    assert outs[3] is None


def test_js_set_cmd_validates():
    outs = run_js(
        "set_cmd",
        [
            {"topic": "fan", "payload": 1},
            {"topic": "heater", "payload": True},
            {"topic": "pump", "payload": 0},
            {"topic": "grow", "payload": 150},
            {"topic": "grow", "payload": 42.4},
            {"topic": "door", "payload": 1},
        ],
    )
    sets = [o["payload"]["set"] for o in outs[:5]]
    assert sets == [{"fan": 1}, {"heater": 1}, {"pump": 0}, {"grow": 100}, {"grow": 42}]
    for o in outs[:5]:
        validate("cmd", o["payload"])
    assert outs[5] is None


def test_js_whatif_request_validates():
    outs = run_js(
        "whatif_req",
        [
            {"topic": "fan", "payload": 1},
            {"topic": "grow", "payload": 60},
            {"topic": "h_s", "payload": "3600"},
            {"topic": "run", "payload": "run"},
        ],
    )
    assert outs[:3] == [None, None, None]
    req = outs[3][0]["payload"]
    validate("whatif_req", req)
    assert req["act"] == {"fan": 1, "heater": 0, "grow": 60} and req["h_s"] == 3600


def test_js_whatif_reports_a_missing_answer():
    outs = run_js(
        "whatif_req",
        [
            {"topic": "tick", "now": 1_000},
            {"topic": "run", "now": 2_000},
            {"topic": "tick", "now": 8_000},
            {"topic": "tick", "now": 12_500},
            {"topic": "tick", "now": 14_500},
        ],
    )
    # nothing pending, still waiting, already reported
    assert outs[0] is None and outs[2] is None and outs[4] is None
    assert "Asking" in outs[1][1]["payload"]
    assert outs[3][0] is None and "No answer" in outs[3][1]["payload"]


def test_js_data_status_empty_live_fault_stale():
    tel = ex("telemetry")
    tick = {"topic": "tick"}
    outs = run_js(
        "freshness",
        [
            {**tick, "now": 1_000},
            {**m(tel), "now": 10_000},
            {**tick, "now": 28_000},
            {**tick, "now": 32_000},
            {**m({**tel, "temp": None, "src": "hw"}), "now": 40_000},
        ],
    )
    st = [o["payload"] for o in outs]
    assert [s["state"] for s in st] == ["empty", "live", "live", "stale", "fault"]
    assert "2025-12-06 10:00:00 UTC" in st[1]["detail"] and "simulated" in st[1]["detail"]
    assert "22 s ago" in st[3]["detail"]
    assert st[4]["title"] == "No value from: temperature" and "real sensors" in st[4]["detail"]


def test_js_display_functions_accept_examples():
    tel = run_js("telemetry", [m(ex("telemetry"))])[0]
    assert len(tel) == 9 and tel[0]["payload"] == 27.4 and tel[8]["payload"].startswith("24.1")
    st = run_js("state_controls", [m(ex("state"))])[0]
    assert [m["payload"] for m in st[:5]] == ["manual", 1, 0, 0, 60] and "accepted" in st[5]["payload"]
    st2 = run_js("state_controls", [m({**ex("state"), "last_cmd": None})])[0]
    assert st2[5]["payload"] == "-"
    pr = run_js("predict", [m(ex("predict"))])[0]
    assert len(pr[0]) == 3 and pr[1]["action"] == "replace" and len(pr[1]["payload"]) == 2
    assert "29.0" in pr[6]["payload"]
    wr = run_js("whatif_res", [m(ex("whatif_res"))])[0]
    assert len(wr[0]["payload"]) == 2 and "-4.50" in wr[1]["payload"]
    al = run_js("alarm", [m(ex("alarm")), m({**ex("alarm"), "severity": "warn"})])
    assert al[0][1]["payload"].startswith("OVERHEAT") and al[1][1] is None and len(al[1][0]["payload"]) == 2
