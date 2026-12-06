"""Integrity: the twin and the fitter must never see the truth plant.

The twin has to learn the greenhouse from telemetry only; otherwise the RMSE numbers would be cheating.
"""

from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GUARDED = [
    *sorted((ROOT / "src/ghdt/twin").rglob("*.py")),
    ROOT / "src/ghdt/calib/fit.py",
    ROOT / "src/ghdt/calib/evaluate.py",
]
FORBIDDEN = [
    re.compile(r"ghdt\.plant"),
    re.compile(r"from\s+\.\.plant"),
    re.compile(r"truth_params"),
    re.compile(r"sim_truth"),
    re.compile(r"sim/truth"),
]


def test_guarded_files_never_touch_truth() -> None:
    offences = []
    for path in GUARDED:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for pat in FORBIDDEN:
            if pat.search(text):
                offences.append(f"{path.relative_to(ROOT)}: {pat.pattern}")
    assert not offences, "truth leak: " + "; ".join(offences)
