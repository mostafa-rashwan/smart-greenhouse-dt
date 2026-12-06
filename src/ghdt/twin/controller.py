"""Predictive controller used in twin mode (section 6.5).

Why: a rule controller reacts only after the temperature is already too high or low. This one also
looks at F = the 30-min forecast *with everything off* ("where will we be if we do nothing?") and
acts early. Hysteresis bands plus a minimum dwell time per actuator stop it from chattering.

  Fan:    ON if F > 29.0 or T > 30.0; OFF if F < 27.0 and T < 28.5; min dwell 120 s.
  Heater: ON if F < 17.0 or T < 16.0; OFF if F > 19.5 and T > 18.0; dwell 120 s; never ON with the fan.
  Pump:   10-s pulse when soil < 35 and >= 120 s since the last pulse; keeps pulsing while soil < 45.
  Grow:   06:00-20:00 and lux < 5000 -> 80 %; lux > 9000 or outside the photoperiod -> 0; dwell 300 s.
All thresholds come from `params.json["controller"]`; all times are message timestamps (sim time).
"""

from __future__ import annotations

NEVER = -(10**15)


class PredictiveController:
    """Stateful decision maker; call `decide` once per telemetry sample."""

    def __init__(self, cfg: dict) -> None:
        self.cfg = cfg
        self.last_change = {"fan": NEVER, "heater": NEVER, "grow": NEVER}
        self.last_value: dict[str, int] | None = None
        self.pump_on_since: int | None = None
        self.pump_last_end = NEVER
        self.pump_latched = False

    def _dwell_ok(self, name: str, now_ms: int, dwell_s: float) -> bool:
        return now_ms - self.last_change[name] >= dwell_s * 1000

    def decide(
        self,
        now_ms: int,
        t_est: float,
        f_off: float,
        soil: float,
        lux: float,
        hour: int,
        current_act: dict,
    ) -> tuple[dict, dict]:
        """Return (desired actuators, reasons for each actuator that should change)."""
        c = self.cfg
        cur = {k: int(current_act.get(k, 0)) for k in ("fan", "heater", "pump", "grow")}
        if self.last_value is not None:  # notice changes made by others (e.g. edge safety)
            for k in ("fan", "heater", "grow"):
                if cur[k] != self.last_value[k]:
                    self.last_change[k] = now_ms
        want = dict(cur)
        reasons: dict[str, str] = {}

        fc = c["fan"]
        if not cur["fan"] and (f_off > fc["on_f"] or t_est > fc["on_t"]):
            if self._dwell_ok("fan", now_ms, fc["dwell_s"]):
                want["fan"] = 1
                reasons["fan"] = (
                    f"T_off(+30m)={f_off:.1f} > {fc['on_f']}"
                    if f_off > fc["on_f"]
                    else f"T={t_est:.1f} > {fc['on_t']}"
                )
        elif cur["fan"] and f_off < fc["off_f"] and t_est < fc["off_t"]:
            if self._dwell_ok("fan", now_ms, fc["dwell_s"]):
                want["fan"] = 0
                reasons["fan"] = f"T_off(+30m)={f_off:.1f} < {fc['off_f']} and T={t_est:.1f} < {fc['off_t']}"

        hc = c["heater"]
        if not cur["heater"] and (f_off < hc["on_f"] or t_est < hc["on_t"]):
            if self._dwell_ok("heater", now_ms, hc["dwell_s"]):
                want["heater"] = 1
                reasons["heater"] = (
                    f"T_off(+30m)={f_off:.1f} < {hc['on_f']}"
                    if f_off < hc["on_f"]
                    else f"T={t_est:.1f} < {hc['on_t']}"
                )
        elif cur["heater"] and f_off > hc["off_f"] and t_est > hc["off_t"]:
            if self._dwell_ok("heater", now_ms, hc["dwell_s"]):
                want["heater"] = 0
                reasons["heater"] = (
                    f"T_off(+30m)={f_off:.1f} > {hc['off_f']} and T={t_est:.1f} > {hc['off_t']}"
                )
        if want["fan"] and want["heater"]:  # interlock: the fan wins, ignoring the heater's dwell
            want["heater"] = 0
            reasons["heater"] = "interlock: fan ON"

        pc = c["pump"]
        if soil < pc["on_soil"]:
            self.pump_latched = True
        elif soil >= pc["latch_until_soil"]:
            self.pump_latched = False
        if cur["pump"]:
            if self.pump_on_since is None:
                self.pump_on_since = now_ms
            if now_ms - self.pump_on_since >= pc["pulse_s"] * 1000:
                want["pump"] = 0
                reasons["pump"] = f"pulse {pc['pulse_s']} s done"
                self.pump_last_end = now_ms
                self.pump_on_since = None
        elif self.pump_latched and now_ms - self.pump_last_end >= pc["min_gap_s"] * 1000:
            want["pump"] = 1
            reasons["pump"] = f"soil={soil:.1f} < {pc['latch_until_soil']} (latched), pulse"
            self.pump_on_since = now_ms

        gc = c["grow"]
        day = gc["start_h"] <= hour < gc["end_h"]
        target = cur["grow"]
        if not day or lux > gc["off_lux"]:
            target = 0
        elif lux < gc["on_lux"]:
            target = int(gc["duty"])
        if target != cur["grow"] and self._dwell_ok("grow", now_ms, gc["dwell_s"]):
            want["grow"] = target
            reasons["grow"] = "outside photoperiod" if not day else f"lux={lux:.0f}"

        for k in ("fan", "heater", "grow"):
            if want[k] != cur[k]:
                self.last_change[k] = now_ms
        self.last_value = dict(want)
        return want, {k: v for k, v in reasons.items() if want[k] != cur[k]}
