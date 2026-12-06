"""Simulation clock: sim time advances in fixed steps, wall time follows at `speed`x.

Why: the whole system uses *sim time* (message `ts`), so we can run 10x faster for demos
or as fast as possible (speed 0) for batch experiments, with identical results.
Sleeping to an absolute deadline (not "sleep dt") stops drift from piling up.
"""

from __future__ import annotations

import time


class SimClock:
    """Simulated clock starting at `start_ms`, running `speed` times faster than real time."""

    def __init__(self, start_ms: int, speed: float = 1.0) -> None:
        if speed < 0:
            raise ValueError("speed must be >= 0")
        self.start_ms = int(start_ms)
        self.speed = float(speed)
        self._sim_ms = float(start_ms)
        self._wall0 = time.monotonic()
        self._sim_elapsed_s = 0.0

    def now_ms(self) -> int:
        """Current simulated time in epoch milliseconds."""
        return int(round(self._sim_ms))

    def advance(self, dt_s: float) -> int:
        """Advance sim time by `dt_s` seconds (no sleeping) and return the new `now_ms`."""
        self._sim_ms += dt_s * 1000.0
        self._sim_elapsed_s += dt_s
        return self.now_ms()

    def sleep_until_next(self, dt_s: float) -> int:
        """Advance by `dt_s` and sleep until the matching wall-clock deadline (speed 0: no sleep)."""
        self.advance(dt_s)
        if self.speed > 0:
            deadline = self._wall0 + self._sim_elapsed_s / self.speed
            delay = deadline - time.monotonic()
            if delay > 0:
                time.sleep(delay)
        return self.now_ms()
