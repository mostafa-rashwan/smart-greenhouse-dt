"""Virtual ESP32 edge logic: telemetry, modes, rule control, safety, watchdog, commands.

Why: this is the "brain on the device", written once as a spec (`contracts/edge_logic.md`)
and implemented twice (here, and in the ESP32 firmware). It must stay safe on its own even
if the twin or the network fails, so safety is applied after every sample and command.

Design: we keep a *requested* actuator set (what the current mode wants) and derive the
*effective* set by applying the safety rules. Telemetry and state always report the
effective set. All timers use message timestamps (simulated time), never the wall clock.
"""

from __future__ import annotations

from dataclasses import replace

from ghdt.common.interfaces import Actuators, SensorReadings
from ghdt.common.schemas import validate

# Thresholds (contracts/edge_logic.md sections 3, 4, 5, 7).
FAN_ON, FAN_OFF = 30.0, 27.0
HEATER_ON, HEATER_OFF = 16.0, 19.0
PUMP_ON, PUMP_OFF = 35.0, 60.0
GROW_ON_LUX, GROW_OFF_LUX, GROW_DUTY = 5000, 9000, 80
PHOTO_START_H, PHOTO_END_H = 6, 20
T_CUTOFF, T_FAN_FORCE, T_UNDER = 35.0, 38.0, 12.0
SOIL_DRY = 20.0
NULL_LIMIT = 3
PUMP_MAX_MS, PUMP_LOCK_MS = 30_000, 60_000
WATCHDOG_MS = 30_000
ALARM_EVERY_MS = 60_000
STATE_EVERY_MS = 60_000
SOIL_RAW_DRY, SOIL_RAW_WET = 3000, 1200

SEVERITY = {"OVERHEAT": "crit", "UNDERTEMP": "warn", "SOIL_DRY": "warn",
            "SENSOR_FAIL": "crit", "TWIN_OFFLINE": "warn"}


def soil_percent(raw: int) -> float:
    """Convert a soil ADC count to % of the calibrated range (3000 = 0 %, 1200 = 100 %)."""
    pct = (SOIL_RAW_DRY - raw) / (SOIL_RAW_DRY - SOIL_RAW_WET) * 100.0
    return round(min(100.0, max(0.0, pct)), 1)


def utc_hour(ts_ms: int) -> int:
    """UTC hour (0..23) of an epoch-ms timestamp."""
    return int(ts_ms // 3_600_000) % 24


class EdgeLogic:
    """Python twin of the ESP32 firmware logic, implementing `EdgeProtocol`."""

    def __init__(self, dev: str = "gh-edge-01", src: str = "pysim", mode: str = "rule") -> None:
        self.dev = dev
        self.src = src
        self.mode = mode
        self.fallback = False
        self.seq = 0
        self.requested = Actuators()
        self._effective = Actuators()
        self.safety: list[str] = []
        self.last_cmd: dict | None = None
        self.t_last: float | None = None  # last non-null indoor temperature
        self.null_count = 0
        self.last_twin_ts: int | None = None
        self.pump_on_since: int | None = None
        self.pump_locked_until: int | None = None
        self._last_alarm: dict[str, int] = {}
        self._last_state_ts: int | None = None
        self._dirty = True  # publish a first state as soon as possible
        self._now = 0

    # ----- EdgeProtocol -------------------------------------------------------------------
    @property
    def actuators(self) -> Actuators:
        """Effective actuator state (after safety)."""
        return replace(self._effective)

    def on_sample(self, r: SensorReadings) -> tuple[dict, list[dict]]:
        """Process one 5-s sample: update modes/rules/safety and build telemetry + alarms."""
        now = int(r.ts)
        self._now = now
        alarms: list[dict] = []
        soil = soil_percent(r.soil_raw)

        if r.temp is None:
            self.null_count += 1
        else:
            self.null_count = 0
            self.t_last = float(r.temp)

        # Watchdog (twin mode only).
        if self.mode == "twin":
            if self.last_twin_ts is None:
                self.last_twin_ts = now
            if not self.fallback and now - self.last_twin_ts > WATCHDOG_MS:
                self._set_fallback(True)
                alarms += self._alarm(now, "TWIN_OFFLINE", None, "no twin/predict for 30 s, rule fallback")

        if self.mode == "rule" or (self.mode == "twin" and self.fallback):
            self._apply_rules(r.temp, soil, r.lux, now)

        self._apply_safety(now)

        # Alarms (rate-limited per code).
        if r.temp is not None and r.temp >= T_CUTOFF:
            alarms += self._alarm(now, "OVERHEAT", r.temp, f"T >= {T_CUTOFF}, heater cut off")
        if r.temp is not None and r.temp <= T_UNDER:
            alarms += self._alarm(now, "UNDERTEMP", r.temp, f"T <= {T_UNDER}")
        if soil < SOIL_DRY:
            alarms += self._alarm(now, "SOIL_DRY", soil, f"soil < {SOIL_DRY} %")
        if self.null_count >= NULL_LIMIT:
            alarms += self._alarm(now, "SENSOR_FAIL", None, f"{self.null_count} consecutive failed reads")

        telemetry = {
            "v": 1, "dev": self.dev, "src": self.src, "seq": self.seq, "ts": now,
            "temp": r.temp, "hum": r.hum, "soil": soil, "soil_raw": int(r.soil_raw), "lux": int(r.lux),
            "t_out": r.t_out, "h_out": r.h_out, "act": self._effective.as_dict(),
            "mode": self.mode, "fallback": self.fallback,
        }
        self.seq += 1
        return telemetry, alarms

    def on_command(self, now_ms: int, cmd: dict) -> dict:
        """Apply a command with the 5.6 precedence; always return the resulting state."""
        now = int(now_ms)
        self._now = now
        cmd_id = str(cmd.get("id", "?"))[:32]
        accepted, reason = True, None
        try:
            validate("cmd", cmd)
        except ValueError as exc:
            accepted, reason = False, f"invalid: {exc}"[:120]

        if accepted:
            if "mode" in cmd:
                self._set_mode(cmd["mode"], now)
            if "set" in cmd:
                if cmd["src"] in ("dashboard", "cli"):
                    if "mode" not in cmd:
                        self._set_mode("manual", now)
                    self._apply_set(cmd["set"])
                elif self.mode != "twin":
                    accepted, reason = False, "not in twin mode"
                elif self.fallback:
                    accepted, reason = False, "fallback active"
                else:
                    self._apply_set(cmd["set"])

        self.last_cmd = {"id": cmd_id, "accepted": accepted, "reason": reason}
        self._apply_safety(now)
        return self._emit_state(now)

    def on_twin_heartbeat(self, ts_ms: int) -> None:
        """A `twin/predict` arrived: feed the watchdog and clear fallback."""
        self.last_twin_ts = int(ts_ms)
        if self.fallback:
            self._set_fallback(False)

    def pop_state_if_due(self, now_ms: int) -> dict | None:
        """Return a state payload if something changed or 60 s passed since the last one."""
        now = int(now_ms)
        if self._dirty or self._last_state_ts is None or now - self._last_state_ts >= STATE_EVERY_MS:
            return self._emit_state(now)
        return None

    def state(self, now_ms: int) -> dict:
        """Current state payload without marking it as published."""
        return {
            "v": 1, "dev": self.dev, "ts": int(now_ms), "act": self._effective.as_dict(),
            "mode": self.mode, "fallback": self.fallback, "last_cmd": self.last_cmd,
            "safety": list(self.safety),
        }

    # ----- internals ----------------------------------------------------------------------
    def _emit_state(self, now: int) -> dict:
        self._dirty = False
        self._last_state_ts = now
        return self.state(now)

    def _set_mode(self, mode: str, now: int) -> None:
        if mode == self.mode:
            return
        self.mode = mode
        self._dirty = True
        if mode == "twin":
            self.last_twin_ts = now  # give the twin a full watchdog period
        elif self.fallback:
            self._set_fallback(False)

    def _set_fallback(self, value: bool) -> None:
        if self.fallback != value:
            self.fallback = value
            self._dirty = True

    def _apply_set(self, values: dict) -> None:
        for key, val in values.items():
            setattr(self.requested, key, int(val))

    def _apply_rules(self, temp: float | None, soil: float, lux: int, now: int) -> None:
        """Baseline hysteresis rules (edge_logic.md section 3) on the requested actuators."""
        req = self.requested
        if temp is not None:
            if temp > FAN_ON:
                req.fan = 1
            elif temp < FAN_OFF:
                req.fan = 0
            if temp < HEATER_ON:
                req.heater = 1
            elif temp > HEATER_OFF:
                req.heater = 0
        if soil < PUMP_ON:
            req.pump = 1
        elif soil > PUMP_OFF:
            req.pump = 0
        daytime = PHOTO_START_H <= utc_hour(now) < PHOTO_END_H
        if not daytime or lux > GROW_OFF_LUX:
            req.grow = 0
        elif lux < GROW_ON_LUX:
            req.grow = GROW_DUTY

    def _apply_safety(self, now: int) -> None:
        """Derive the effective actuators from the requested ones (edge_logic.md section 4)."""
        eff = replace(self.requested)
        safety: list[str] = []
        if self.t_last is not None and self.t_last >= T_CUTOFF:
            eff.heater = 0
            safety.append("HEATER_CUTOFF")
        if self.t_last is not None and self.t_last >= T_FAN_FORCE:
            eff.fan = 1
            safety.append("FAN_FORCED")
        if self.null_count >= NULL_LIMIT:
            eff.heater = 0
            safety.append("SENSOR_FAIL_SAFE")
        if eff.fan and eff.heater:
            eff.heater = 0
            safety.append("INTERLOCK")

        # Pump run-time limit and lockout.
        if self.pump_locked_until is not None and now >= self.pump_locked_until:
            self.pump_locked_until = None
        if self.pump_locked_until is None and eff.pump and self.pump_on_since is not None \
                and now - self.pump_on_since >= PUMP_MAX_MS:
            self.pump_locked_until = now + PUMP_LOCK_MS
            self.requested.pump = 0
        if self.pump_locked_until is not None:
            eff.pump = 0
            safety.append("PUMP_LOCKOUT")
        if eff.pump and not self._effective.pump:
            self.pump_on_since = now
        elif not eff.pump:
            self.pump_on_since = None

        if eff != self._effective or safety != self.safety:
            self._dirty = True
        self._effective = eff
        self.safety = safety

    def _alarm(self, now: int, code: str, value: float | None, msg: str) -> list[dict]:
        last = self._last_alarm.get(code)
        if last is not None and now - last < ALARM_EVERY_MS:
            return []
        self._last_alarm[code] = now
        return [{"v": 1, "ts": now, "src": "edge", "code": code, "severity": SEVERITY[code],
                 "value": value, "msg": msg}]
