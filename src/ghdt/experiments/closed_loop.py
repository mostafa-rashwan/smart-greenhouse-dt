"""Batch closed loop (mode D): truth plant + edge logic + twin engine wired in-process, no MQTT.

Why: the control comparison (X1 to X3) and the what-if scenarios (W1 to W3) need many simulated hours with
identical weather, far faster than real time. The three objects are connected exactly like the MQTT path:
every 1 s the plant steps with the edge's effective actuators; every 5 s the edge samples the sensors and
publishes telemetry, the twin answers with a prediction (its `ts` feeds the edge watchdog) and possibly
commands, which go to `edge.on_command`, whose `state` goes back to `engine.on_state`.
This module (like `calib/experiments.py`) is the only experiments code that touches the plant: it records the
hidden truth next to the telemetry for the *control* KPIs. The twin itself never sees it.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from ghdt.calib.experiments import to_ms
from ghdt.edge.logic import EdgeLogic
from ghdt.plant.plant import Plant
from ghdt.twin.engine import TwinEngine
from ghdt.twin.model import PARAMS_PATH

SAMPLE_S = 5


@dataclass
class Ctx:
    """What an event callback may touch."""

    plant: Plant
    edge: EdgeLogic
    engine: TwinEngine
    t_s: int
    notes: dict = field(default_factory=dict)

    def cmd(self, **kw) -> dict:
        """Send a CLI command to the edge (and its state to the twin); returns the state."""
        c = {"v": 1, "id": f"x-{self.t_s}", "src": "cli", "ts": self.plant.now_ms, **kw}
        st = self.edge.on_command(self.plant.now_ms, c)
        self.engine.on_state(st)
        return st


Event = tuple[int, Callable[[Ctx], None]]  # (seconds since start, callback)


def run(
    mode: str,
    seed: int,
    hours: float,
    overrides: dict | None = None,
    start: str = "2026-06-24T00:00:00Z",
    events: list[Event] | None = None,
    params_path: Path = PARAMS_PATH,
) -> pd.DataFrame:
    """Run the loop and return one row per 5-s sample (telemetry + twin outputs + truth).

    `mode` is the edge boot mode (`manual` with no commands = no control). `events` run at their time (before
    the plant step) and may send commands or change the plant (e.g. a fan failure). Alarms (edge and twin)
    are in `df.attrs["alarms"]`, event notes in `df.attrs["notes"]`.
    """
    start_ms = to_ms(start)
    plant = Plant(seed, start_ms, overrides=overrides)
    edge = EdgeLogic(mode=mode)
    engine = TwinEngine(params_path, validate_out=False)
    ctx = Ctx(plant, edge, engine, 0)
    pending = sorted(events or [], key=lambda e: e[0])
    rows: list[dict] = []
    alarms: list[dict] = []
    for t in range(int(hours * 3600)):
        while pending and pending[0][0] <= t:
            ctx.t_s = t
            pending.pop(0)[1](ctx)
        plant.step(1.0, edge.actuators)
        if (t + 1) % SAMPLE_S:
            continue
        tel, al = edge.on_sample(plant.read_sensors())
        alarms += al
        pred, cmds, al2 = engine.on_telemetry(tel)
        alarms += al2
        if pred is not None:
            edge.on_twin_heartbeat(pred["ts"])
        for c in cmds:
            engine.on_state(edge.on_command(plant.now_ms, c))
        st = edge.pop_state_if_due(plant.now_ms)
        if st is not None:
            engine.on_state(st)
        tr = plant.truth()
        row = {
            "ts": tel["ts"],
            "temp": tel["temp"],
            "soil": tel["soil"],
            "lux": tel["lux"],
            "t_out": tel["t_out"],
            "mode": tel["mode"],
            "fallback": tel["fallback"],
            "T_a": tr["T_a"],
            "soil_true": tr["soil"],
            **{f"act_{k}": v for k, v in tel["act"].items()},
        }
        if pred is not None:
            row.update(
                {k: pred[k] for k in ("t_est", "t_pred_h", "t_pred_h_off", "t_pred_h_for_now", "rmse_h")}
            )
        rows.append(row)
    df = pd.DataFrame(rows)
    df["time"] = pd.to_datetime(df["ts"], unit="ms", utc=True)
    df.attrs["alarms"] = alarms
    df.attrs["notes"] = ctx.notes
    return df
