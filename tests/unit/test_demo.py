"""The browser demo: its session gives the same results as the batch loop, and its file list is complete.

Why: the page (demo/) runs the project's Python in the browser and loads only the files named in
`demo/files.json`. A forgotten file would break the published page without breaking anything else here.
"""

from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "demo"))
from session import START, Session  # noqa: E402

from ghdt.experiments.closed_loop import run  # noqa: E402


@pytest.mark.parametrize("mode", ["rule", "twin"])
def test_session_matches_the_batch_loop(mode):
    s = Session(mode, seed=777)
    points = s.advance(3600)["points"]
    df = run(mode, 777, 1, start=START.strftime("%Y-%m-%dT%H:%M:%SZ")).set_index("ts")
    assert len(points) == 60
    for p in points:
        assert p["measured"] == df.temp[p["ts"]] or p["measured"] is None
        assert p["estimate"] == df.t_est[p["ts"]]


def test_manual_command_and_safety_are_reported():
    s = Session("twin")
    s.advance(600)
    v = s.command({"set": {"fan": 1}})
    assert v["mode"] == "manual" and v["act"]["fan"] == 1
    assert [e["text"] for e in v["events"]][-2:] == ["Mode changed to manual", "Fan on (you)"]
    v = s.command({"set": {"heater": 1}})  # the interlock keeps the heater off while the fan runs
    assert v["act"]["heater"] == 0 and "cannot run together with the fan" in v["events"][-1]["text"]
    json.dumps(v, allow_nan=False)


def test_event_log_explains_the_twin_and_does_not_repeat_safety_actions():
    s = Session("twin")
    log = [e["text"] for e in s.advance(4 * 3600)["events"]]
    assert any(t.startswith("Fan on (twin: ") and t.endswith("if all devices were off)") for t in log)
    s.command({"set": {"heater": 1, "fan": 0}})  # past 35 °C the edge cuts the heater repeatedly
    events = [e for e in s.advance(2 * 3600)["events"] if e["text"].startswith("Heater")]
    assert events and all("edge safety" in e["text"] for e in events)
    gaps = [b["ts"] - a["ts"] for a, b in zip(events, events[1:], strict=False)]
    assert min(gaps) >= 600_000


def test_whatif_answers_without_changing_the_greenhouse():
    s = Session("rule")
    s.advance(600)
    before = s.edge.actuators
    res = s.whatif({"fan": 0, "heater": 1, "grow": 0}, 1800)
    assert res["t_end"] > res["baseline_t_end"] + 1 and s.edge.actuators == before


def test_file_list_is_enough_to_run_the_demo(tmp_path):
    for name in json.loads((ROOT / "demo" / "files.json").read_text(encoding="utf-8")):
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copy(ROOT / name, tmp_path / name)
    code = (
        f"import sys; sys.path[:0] = [r'{tmp_path / 'src'}', r'{tmp_path / 'demo'}']\n"
        "import ghdt, session\n"
        f"assert ghdt.__file__.startswith(r'{tmp_path}'), ghdt.__file__\n"
        "s = session.Session('twin'); s.advance(5400); s.command({'mode': 'rule'})\n"
        "s.whatif({'fan': 1}, 1800); s.advance(60)\n"
    )
    subprocess.run([sys.executable, "-c", code], check=True, timeout=50, cwd=tmp_path)
