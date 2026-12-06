"""Generate the calibration / validation datasets E1 to E5 (section 6.7) in batch mode.

Why: to identify the twin we need informative data: free response, heater steps, fan steps, random
excitation (PRBS) and a realistic closed loop. This is the ONLY calib module allowed to drive the
truth plant. It records exactly what the edge would publish (telemetry) to `data/calib/E{n}.csv`,
and the hidden truth separately to `E{n}_truth.csv` (evaluation only; the fitter never reads it).
Actuators are set through `EdgeLogic` commands (manual mode) or its rule mode (E5), so edge safety
applies just as it would on the real device.
"""

from __future__ import annotations

import csv
import random
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from ghdt.common.interfaces import Actuators
from ghdt.edge.logic import EdgeLogic
from ghdt.plant.plant import Plant

ROOT = Path(__file__).resolve().parents[3]
CALIB_DIR = ROOT / "data" / "calib"
VALID_DIR = ROOT / "data" / "validation"
SAMPLE_S = 5

TEL_COLUMNS = [
    "ts",
    "seq",
    "temp",
    "hum",
    "soil",
    "soil_raw",
    "lux",
    "t_out",
    "h_out",
    "act_fan",
    "act_heater",
    "act_pump",
    "act_grow",
    "mode",
    "fallback",
]
TRUTH_COLUMNS = ["ts", "T_a", "T_m", "rh", "soil", "S", "T_out", "heater_h"]

Schedule = Callable[[int], dict]  # seconds since start -> desired actuator dict (manual mode)


@dataclass(frozen=True)
class Experiment:
    """One dataset definition."""

    name: str
    seed: int
    start: str  # ISO UTC
    hours: float
    split: str  # train | validation
    mode: str  # manual (scripted) | rule | twin


EXPERIMENTS = {
    "E1": Experiment("E1", 101, "2026-06-15T00:00:00Z", 24, "train", "manual"),
    "E2": Experiment("E2", 102, "2026-06-16T20:00:00Z", 4, "train", "manual"),
    "E3": Experiment("E3", 103, "2026-06-17T10:00:00Z", 4, "train", "manual"),
    "E4": Experiment("E4", 104, "2026-06-18T06:00:00Z", 12, "train", "manual"),
    "E5": Experiment("E5", 205, "2026-06-20T00:00:00Z", 24, "validation", "rule"),
    "E6": Experiment("E6", 306, "2026-06-22T00:00:00Z", 24, "validation", "twin"),
}
TRAIN = ["E1", "E2", "E3", "E4"]


def to_ms(iso: str) -> int:
    """ISO-8601 UTC to epoch ms."""
    return int(datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(UTC).timestamp() * 1000)


def schedule_for(name: str, seed: int) -> Schedule:
    """Scripted actuator schedule for E1 to E4."""
    if name == "E1":
        return lambda t: {"fan": 0, "heater": 0, "pump": 0, "grow": 0}
    if name == "E2":
        return lambda t: {
            "fan": 0,
            "heater": int((t // 1200) % 2 == 0 and t < 6 * 2400),
            "pump": 0,
            "grow": 0,
        }
    if name == "E3":
        return lambda t: {
            "fan": int((t // 1200) % 2 == 0 and t < 6 * 2400),
            "heater": 0,
            "pump": 0,
            "grow": 0,
        }
    if name == "E4":
        rng = random.Random(seed)
        segments: list[tuple[int, dict]] = []
        t = 0
        while t < 12 * 3600:
            state = rng.choice(["off", "fan", "heater", "heater", "fan"])
            segments.append(
                (
                    t,
                    {
                        "fan": int(state == "fan"),
                        "heater": int(state == "heater"),
                        "pump": 0,
                        "grow": rng.choice([0, 0, 40, 80]),
                    },
                )
            )
            t += int(rng.uniform(5, 20) * 60)

        def sched(tt: int) -> dict:
            cur = segments[0][1]
            for start, act in segments:
                if start > tt:
                    break
                cur = act
            return cur

        return sched
    raise ValueError(f"no scripted schedule for {name}")


def run_experiment(
    exp: Experiment, edge_factory: Callable[[], object] | None = None, twin: object | None = None
) -> tuple[list[dict], list[dict]]:
    """Run one experiment; return (telemetry rows, truth rows).

    `twin` (optional, for E6) must offer `on_telemetry(tel) -> (predict, cmds, alarms)` and `on_state(state)`;
    its commands are fed back to the edge, exactly as over MQTT but without a broker.
    """
    start = to_ms(exp.start)
    plant = Plant(exp.seed, start)
    edge = edge_factory() if edge_factory else EdgeLogic(mode="manual" if exp.mode == "manual" else exp.mode)
    sched = schedule_for(exp.name, exp.seed) if exp.mode == "manual" else None
    last_set: dict | None = None
    tel_rows: list[dict] = []
    truth_rows: list[dict] = []
    n_steps = int(exp.hours * 3600)
    for t in range(n_steps):
        if sched is not None and t % SAMPLE_S == 0:
            want = sched(t)
            if want != last_set:
                cmd = {"v": 1, "id": f"{exp.name}-{t}", "src": "cli", "ts": plant.now_ms, "set": want}
                state = edge.on_command(plant.now_ms, cmd)
                if twin is not None:
                    twin.on_state(state)
                last_set = want
        plant.step(1.0, edge.actuators)
        if (t + 1) % SAMPLE_S == 0:
            tel, _alarms = edge.on_sample(plant.read_sensors())
            tel_rows.append(flatten(tel))
            truth_rows.append(plant.truth())
            if twin is not None:
                predict, cmds, _ = twin.on_telemetry(tel)
                if predict is not None:
                    edge.on_twin_heartbeat(predict["ts"])
                for c in cmds:
                    twin.on_state(edge.on_command(plant.now_ms, c))
            state = edge.pop_state_if_due(plant.now_ms)
            if state is not None and twin is not None:
                twin.on_state(state)
    return tel_rows, truth_rows


def flatten(tel: dict) -> dict:
    """Telemetry payload -> one CSV row with act_* columns."""
    row = {k: tel[k] for k in TEL_COLUMNS if k in tel}
    for k, v in tel["act"].items():
        row[f"act_{k}"] = v
    return row


def write_csv(path: Path, rows: list[dict], columns: list[str]) -> None:
    """Write rows (None -> empty cell)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=columns, extrasaction="ignore")
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r.get(k) is None else r.get(k)) for k in columns})


def generate(names: list[str] | None = None, twin_factory: Callable[[], object] | None = None) -> list[Path]:
    """Generate the requested datasets (default E1 to E5; E6 only with a `twin_factory`)."""
    out = []
    for name in names or ["E1", "E2", "E3", "E4", "E5"]:
        exp = EXPERIMENTS[name]
        if exp.mode == "twin" and twin_factory is None:
            continue
        twin = twin_factory() if exp.mode == "twin" and twin_factory else None
        tel, truth = run_experiment(exp, twin=twin)
        folder = CALIB_DIR if exp.split == "train" else VALID_DIR
        path = folder / f"{name}.csv"
        write_csv(path, tel, TEL_COLUMNS)
        write_csv(folder / f"{name}_truth.csv", truth, TRUTH_COLUMNS)
        out.append(path)
    return out


def generate_twin_mode_e6(twin_factory: Callable[[], object]) -> Path:
    """E6: twin-mode closed loop with the calibrated params (needs the T07 engine)."""
    return generate(["E6"], twin_factory=twin_factory)[0]


def actuator_dict(a: Actuators) -> dict:
    """Small helper for scripts/tests."""
    return a.as_dict()
