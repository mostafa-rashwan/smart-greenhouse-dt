"""Recorder: payload -> InfluxDB line protocol for every contract example; CSV flattening; routing."""

from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from ghdt.common.settings import Settings
from ghdt.common.topics import Topics
from ghdt.recorder.csvlog import CsvLog, flatten
from ghdt.recorder.influx import measurement_for, to_point
from ghdt.recorder.service import Recorder

ROOT = Path(__file__).resolve().parents[2]
EX = ROOT / "contracts" / "examples"
TEAM = "gh-test01"
T = Topics(TEAM)
TOPIC = {
    "telemetry": T.telemetry,
    "predict": T.predict,
    "cmd": T.cmd,
    "state": T.state,
    "alarm": T.alarm,
    "sim_truth": T.sim_truth,
    "sim_env": T.sim_env,
    "status": T.status,
    "whatif_req": T.whatif_req,
    "whatif_res": T.whatif_res,
}
EXPECTED = {
    "telemetry": "telemetry",
    "predict": "twin",
    "cmd": "command",
    "state": "state",
    "alarm": "alarm",
    "sim_truth": "truth",
}


def load(name):
    return json.loads((EX / f"{name}.json").read_text(encoding="utf-8"))


@pytest.mark.parametrize("name", sorted(TOPIC))
def test_every_example_routes_and_converts(name):
    meas = measurement_for(TOPIC[name], T.prefix)
    assert meas == EXPECTED.get(name)
    if meas is None:
        return
    msg = load(name)
    line = to_point(meas, msg, TEAM).to_line_protocol()
    assert line.startswith(meas)
    assert line.endswith(str(msg["ts"]))  # ms precision, time = ts


def test_telemetry_line_types():
    line = to_point("telemetry", load("telemetry"), TEAM).to_line_protocol()
    assert "dev=gh-edge-01" in line and "mode=twin" in line and "src=pysim" in line
    assert "temp=27.4 " in line and "lux=5400," in line and "lux=5400i" not in line  # floats always
    assert "fan=0i" in line and "grow=40i" in line and "soil_raw=2238i" in line and "fallback=0i" in line


def test_twin_nulls_skipped_and_team_tag():
    msg = {**load("predict"), "t_pred_h_for_now": None, "rmse_h": None}
    line = to_point("twin", msg, TEAM).to_line_protocol()
    assert f"team={TEAM}" in line
    assert "t_pred_h_for_now" not in line and "rmse_h=" not in line
    assert "t_est=27.5" in line


def test_state_alarm_command():
    s = to_point("state", load("state"), TEAM).to_line_protocol()
    assert "mode=manual" in s and "accepted=1i" in s and "fan=1i" in s
    a = to_point("alarm", load("alarm"), TEAM).to_line_protocol()
    assert "code=OVERHEAT" in a and "severity=crit" in a and "value=35.2" in a
    c = to_point("command", load("cmd"), TEAM).to_line_protocol()
    assert "src=dashboard" in c and 'id="dash-8f3a2c"' in c and "payload=" in c


def test_state_with_null_last_cmd():
    msg = {**load("state"), "last_cmd": None}
    assert "accepted" not in to_point("state", msg, TEAM).to_line_protocol()


def test_flatten():
    row = flatten(load("predict"))
    assert row["params_tau"] == 812.0
    assert json.loads(row["traj"])[0][1] == 27.5
    row2 = flatten(load("telemetry"))
    assert row2["act_grow"] == 40


class FakeSink:
    def __init__(self):
        self.points = []

    def write(self, pt):
        self.points.append(pt)


def test_command_acknowledgements_reach_the_csv(tmp_path):
    """The first state after boot has `last_cmd: null`; later acknowledgements must still be recorded."""
    log = CsvLog(base=tmp_path)
    log.write("state", {**load("state"), "last_cmd": None})
    log.write("state", load("state"))
    log.write("cmd", load("cmd"))
    log.write("cmd", {"v": 1, "id": "dash-2", "src": "dashboard", "ts": 1, "mode": "twin"})
    log.close()
    states = list(csv.DictReader((log.dir / "state.csv").open(encoding="utf-8")))
    assert states[1]["last_cmd_id"] == "dash-8f3a2c" and states[1]["last_cmd_accepted"] == "True"
    cmds = list(csv.DictReader((log.dir / "cmd.csv").open(encoding="utf-8")))
    assert cmds[1]["mode"] == "twin"


def test_unknown_topic_is_not_used_as_a_file_name(tmp_path):
    log = CsvLog(base=tmp_path)
    rec = Recorder(Settings.load(env_file=None), None, log)
    rec.handle(f"{rec.topics.prefix}/what?:now", b'{"v": 1, "ts": 1}')
    log.close()
    assert rec.counts["unknown topic"] == 1
    assert list(log.dir.iterdir()) == []


def test_recorder_never_crashes_and_writes_csv(tmp_path):
    s = Settings.load(env_file=None)
    sink, log = FakeSink(), CsvLog(base=tmp_path)
    rec = Recorder(s, sink, log)
    t = rec.topics
    rec.handle(t.telemetry, json.dumps(load("telemetry")).encode())
    rec.handle(t.telemetry, b"not json")
    rec.handle(t.predict, b"[1,2]")
    rec.handle(t.alarm, json.dumps({"v": 1}).encode())  # no ts
    rec.handle(t.status, json.dumps(load("status")).encode())  # CSV only
    log.close()
    assert rec.counts["telemetry"] == 1 and rec.counts["status"] == 1 and rec.counts["bad"] == 3
    assert len(sink.points) == 1
    rows = list(csv.DictReader((log.dir / "telemetry.csv").open(encoding="utf-8")))
    assert rows[0]["act_fan"] == "0" and rows[0]["temp"] == "27.4"
