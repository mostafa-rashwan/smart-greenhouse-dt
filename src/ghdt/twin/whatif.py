"""What-if: "what would the temperature do over the next N minutes if I switched X?" (no side effects).

Why: an operator (or the report) can test a decision on the twin before doing it on the real
greenhouse. We start from the twin's current Kalman estimate, run the model once with the current
actuators (baseline) and once with the requested ones (scenario), and return both trajectories.
The engine's state is only read, never changed.
"""

from __future__ import annotations

from dataclasses import dataclass

from ghdt.twin.forecast import GROW_LUX_FULL, ExogenousEstimator, forecast
from ghdt.twin.model import ModelParams


@dataclass(frozen=True)
class Snapshot:
    """What a what-if needs from the engine, copied at request time."""

    ts: int
    t_est: float
    act: dict
    params: ModelParams
    est: ExogenousEstimator
    step_s: int = 60


class _Override:
    """Exogenous assumptions with optional constant T_out / lux from the request."""

    def __init__(self, base: ExogenousEstimator, t_out: float | None, lux: float | None) -> None:
        self.base, self.t_out, self.lux = base, t_out, lux

    def t_out_at(self, ts_ms: int) -> float:
        return self.t_out if self.t_out is not None else self.base.t_out_at(ts_ms)

    def lux_at(self, ts_ms: int) -> float:
        return self.lux if self.lux is not None else self.base.lux_at(ts_ms)


def _round(traj: list[list[float]]) -> list[list[float]]:
    return [[int(t), round(v, 3)] for t, v in traj]


def run_whatif(snap: Snapshot, req: dict) -> dict:
    """Build the `twin/whatif/res` payload for request `req`."""
    h_s = int(req.get("h_s", 1800))
    scen_act = {**snap.act, **{k: int(v) for k, v in (req.get("act") or {}).items()}}
    est = _Override(snap.est, req.get("t_out"), req.get("lux"))
    base = forecast(snap.t_est, snap.ts, snap.act, est, snap.params, h_s=h_s, step_s=snap.step_s)  # type: ignore[arg-type]
    # The assumed light is the measured one, which already contains the lamp at its current duty.
    lamp = 0.0
    if req.get("lux") is None:
        lamp = GROW_LUX_FULL * (scen_act["grow"] - snap.act["grow"]) / 100.0
    scen = forecast(
        snap.t_est, snap.ts, scen_act, est, snap.params, h_s=h_s, step_s=snap.step_s, lux_offset=lamp  # type: ignore[arg-type]
    )
    return {
        "v": 1,
        "id": str(req.get("id", "wi")),
        "ts": int(snap.ts),
        "h_s": h_s,
        "traj": _round(scen),
        "baseline_traj": _round(base),
        "t_end": round(scen[-1][1], 3),
        "baseline_t_end": round(base[-1][1], 3),
    }
