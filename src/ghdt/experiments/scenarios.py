"""Experiment definitions (section 6.8): control comparison X1 to X3 and what-if scenarios W1 to W3.

Why: one place that says exactly what was run, so the report and the code agree.
  X1 no control (edge in `manual`, nothing commanded; edge safety still active), X2 edge `rule` mode,
  X3 twin mode (predictive controller), all with weather seed 777 for 48 h from 2026-06-24 00:00 UTC.
  W1 fan forced ON for 30 min at 13:00 and W2 heater ON for 30 min at 03:00 (rule-mode day, seed 777): just
  before forcing, the twin is asked "what if?"; afterwards we compare its answer with what happened.
  W3 fan failure at 12:00 in twin mode: the fan is still commanded but has no effect in the plant; the twin's
  forecast error grows (and FORECAST_OVERHEAT may fire) because its model still assumes a working fan.
  Seeds: ten 24-h days whose weather was never used for fitting, tuning or comparing model variants (E5 was
  looked at while choosing the fit), each run in rule and in twin mode. One lucky day proves little.
"""

from __future__ import annotations

from ghdt.experiments.closed_loop import Ctx, Event

SEED = 777
START = "2026-06-24T00:00:00Z"
CONTROL = {"X1": ("manual", "no control"), "X2": ("rule", "rule (edge)"), "X3": ("twin", "twin (predictive)")}
CONTROL_HOURS = 48
WHATIF_H_S = 1800
TEST_SEEDS = tuple(range(501, 511))
TEST_HOURS = 24
TEST_START = "2026-07-01T00:00:00Z"


def _whatif_then_force(name: str, act: dict, back_after_s: int) -> list[Event]:
    """At the event time: ask the twin, then force `act` (manual) and return to rule mode later."""

    def ask_and_force(ctx: Ctx) -> None:
        req = {"v": 1, "id": name, "h_s": WHATIF_H_S, "act": act, "t_out": None, "lux": None}
        ctx.notes[name] = {"res": ctx.engine.whatif(req), "t_s": ctx.t_s}
        ctx.cmd(set=act)

    def back(ctx: Ctx) -> None:
        ctx.cmd(mode="rule")

    return [(0, ask_and_force), (back_after_s, back)]


def whatif_events() -> list[Event]:
    """W1 (13:00 fan ON) and W2 (03:00 heater ON), 30 min each, on one rule-mode day."""
    ev: list[Event] = []
    for name, hour, act in (("W1", 13, {"fan": 1, "heater": 0}), ("W2", 3, {"fan": 0, "heater": 1})):
        for dt, fn in _whatif_then_force(name, act, WHATIF_H_S):
            ev.append((hour * 3600 + dt, fn))
    return ev


W12 = {"mode": "rule", "hours": 16, "start": START}

W3_START = "2026-06-24T06:00:00Z"
W3_FAIL_S = 6 * 3600  # 12:00


def fan_failure_events() -> list[Event]:
    """W3: the fan stops working at 12:00 (still commanded, no physical effect)."""

    def fail(ctx: Ctx) -> None:
        ctx.plant.fan_effective = False
        ctx.notes["W3"] = {"t_s": ctx.t_s, "ts": ctx.plant.now_ms}

    return [(W3_FAIL_S, fail)]


W3 = {"mode": "twin", "hours": 10, "start": W3_START}
