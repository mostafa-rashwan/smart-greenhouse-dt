"""One browser session of the demo: simulated greenhouse + edge + twin, stepped by the page.

Why: visitors should be able to try the project without installing anything. This file only connects the
project's own classes, in the same order as `ghdt.experiments.closed_loop`, and returns plain dictionaries for
the page to draw. There is no MQTT here; the three parts call each other directly.
"""

from __future__ import annotations

from datetime import UTC, datetime

from ghdt.edge.logic import EdgeLogic
from ghdt.plant.plant import Plant
from ghdt.twin.engine import TwinEngine

SAMPLE_S = 5  # the edge samples every 5 s, as in the real loop
POINT_S = 60  # the chart gets one point per simulated minute
SEED = 777  # same weather as the control comparison in the report
START = datetime(2026, 6, 24, 6, 0, tzinfo=UTC)
SAFETY_EVERY_MS = 10 * 60_000  # near a safety limit a device can flicker: log it once per 10 min
NAMES = {"fan": "Fan", "heater": "Heater", "pump": "Pump", "grow": "Grow light"}
SAFETY = {  # why the edge may refuse a command (contracts/edge_logic.md, section 4)
    "HEATER_CUTOFF": "no heating at 35 °C or above",
    "FAN_FORCED": "the fan must run at 38 °C or above",
    "SENSOR_FAIL_SAFE": "no heating without a temperature reading",
    "INTERLOCK": "the heater cannot run together with the fan",
    "PUMP_LOCKOUT": "the pump rests for 60 s after a 30 s run",
}


class Session:
    """Holds the three parts and collects what happened since the page last asked."""

    def __init__(self, mode: str = "twin", seed: int = SEED) -> None:
        start_ms = int(START.timestamp() * 1000)
        self.plant = Plant(seed, start_ms)
        self.edge = EdgeLogic(mode=mode)
        self.twin = TwinEngine()
        self.t_s = 0
        self.telemetry: dict | None = None
        self.predict: dict | None = None
        self.points: list[dict] = []
        self.events: list[dict] = []
        self._n_cmd = 0
        self._last_safety: dict[str, int] = {}

    # ------------------------------------------------------------------ called by the page
    def advance(self, seconds: int) -> dict:
        """Run `seconds` of simulated time and return the new state."""
        for _ in range(int(seconds)):
            self.plant.step(1.0, self.edge.actuators)
            self.t_s += 1
            if self.t_s % SAMPLE_S == 0:
                self._sample()
        return self.view()

    def command(self, change: dict) -> dict:
        """Send `{"mode": ...}` or `{"set": {...}}` to the edge, as the Node-RED dashboard does."""
        self._n_cmd += 1
        now, before, mode = self.plant.now_ms, self.edge.actuators.as_dict(), self.edge.mode
        cmd = {"v": 1, "id": f"dash-{self._n_cmd}", "src": "dashboard", "ts": now, **change}
        state = self.edge.on_command(now, cmd)
        self.twin.on_state(state)
        if not state["last_cmd"]["accepted"]:
            self._event(f"Command rejected: {state['last_cmd']['reason']}")
        if self.edge.mode != mode:
            self._event(f"Mode changed to {self.edge.mode}")
        self._log_devices(before, "you")
        if "set" in change and any(self.edge.actuators.as_dict()[k] != v for k, v in change["set"].items()):
            self._event(f"The edge changed your command: {'; '.join(SAFETY[s] for s in state['safety'])}")
        return self.view()

    def whatif(self, act: dict, h_s: int) -> dict:
        """Ask the twin what would happen with the devices `act` for `h_s` seconds."""
        req = {"v": 1, "id": "demo", "h_s": int(h_s), "act": act, "t_out": None, "lux": None}
        return self.twin.whatif(req)

    def view(self) -> dict:
        """Everything the page shows; new chart points and events are handed over once."""
        points, events, self.points, self.events = self.points, self.events, [], []
        state = self.edge.state(self.plant.now_ms)
        return {
            "ts": self.plant.now_ms,
            "telemetry": self.telemetry,
            "predict": self.predict,
            "act": state["act"],
            "mode": state["mode"],
            "safety": state["safety"],
            "points": points,
            "events": events,
        }

    # ------------------------------------------------------------------ internals
    def _sample(self) -> None:
        """One 5-s cycle: sensors -> edge -> twin -> commands back to the edge."""
        now, before = self.plant.now_ms, self.edge.actuators.as_dict()
        tel, alarms = self.edge.on_sample(self.plant.read_sensors())
        self._log_devices(before, "edge rules" if tel["mode"] == "rule" else "edge safety")
        predict, cmds, twin_alarms = self.twin.on_telemetry(tel)
        if predict is not None:
            self.edge.on_twin_heartbeat(predict["ts"])
            self.predict = predict
        for cmd in cmds:
            before = self.edge.actuators.as_dict()
            self.twin.on_state(self.edge.on_command(now, cmd))
            self._log_devices(before, "twin")
        state = self.edge.pop_state_if_due(now)
        if state is not None:
            self.twin.on_state(state)
        for a in [*alarms, *twin_alarms]:
            self._event(f"Alarm {a['code']}: {a['msg']}")
        self.telemetry = tel
        if self.t_s % POINT_S == 0 and predict is not None:
            self.points.append(
                {
                    "ts": tel["ts"],  # the reading's own time, a few ms off the full minute
                    "measured": tel["temp"],
                    "estimate": predict["t_est"],
                    "earlier": predict["t_pred_h_for_now"],
                }
            )

    def _log_devices(self, before: dict, cause: str) -> None:
        for key, value in self.edge.actuators.as_dict().items():
            if value != before[key]:
                if cause == "edge safety":
                    if self.plant.now_ms - self._last_safety.get(key, 0) < SAFETY_EVERY_MS:
                        continue
                    self._last_safety[key] = self.plant.now_ms
                why = cause
                if cause == "twin" and key in ("fan", "heater"):  # these two are decided by the forecast
                    why = f"twin: {self.predict['t_pred_h_off']:.1f} °C in 30 min if all devices were off"
                what = f"{value} %" if key == "grow" and value else ("on" if value else "off")
                self._event(f"{NAMES[key]} {what} ({why})")

    def _event(self, text: str) -> None:
        self.events.append({"ts": self.plant.now_ms, "text": text})
