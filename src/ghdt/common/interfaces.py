"""In-process contracts between the plant, the edge and the twin.

Why: these small types let the plant (T01), edge (T02) and twin (T03/T07) be written in
parallel. Each side only depends on these shapes, never on the other side's code.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from typing import Protocol


@dataclass
class Actuators:
    """Actuator commands. fan/heater/pump are 0/1; grow is PWM duty 0..100 %."""

    fan: int = 0
    heater: int = 0
    pump: int = 0
    grow: int = 0

    def as_dict(self) -> dict[str, int]:
        """Return the `act` object used in telemetry/state payloads."""
        return asdict(self)


@dataclass
class SensorReadings:
    """Raw readings, as an ESP32 would read them (None = sensor read failed)."""

    ts: int
    temp: float | None
    hum: float | None
    soil_raw: int
    lux: int
    t_out: float | None
    h_out: float | None


class PlantProtocol(Protocol):
    """The (hidden) physical greenhouse."""

    def step(self, dt_s: float, act: Actuators) -> None: ...
    def read_sensors(self) -> SensorReadings: ...
    def truth(self) -> dict: ...  # sim/truth payload without v

    @property
    def now_ms(self) -> int: ...


class EdgeProtocol(Protocol):
    """The ESP32 logic: sampling, safety, modes, command handling."""

    def on_sample(self, r: SensorReadings) -> tuple[dict, list[dict]]: ...  # (telemetry, alarms)
    def on_command(self, now_ms: int, cmd: dict) -> dict: ...  # returns state payload
    def on_twin_heartbeat(self, ts_ms: int) -> None: ...
    def pop_state_if_due(self, now_ms: int) -> dict | None: ...

    @property
    def actuators(self) -> Actuators: ...


class TwinProtocol(Protocol):
    """The digital twin: estimation, forecast, control, what-if."""

    def on_telemetry(self, tel: dict) -> tuple[dict, list[dict], list[dict]]: ...  # (predict, cmds, alarms)
    def on_state(self, state: dict) -> None: ...
    def whatif(self, req: dict) -> dict: ...
