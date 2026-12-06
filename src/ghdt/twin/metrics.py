"""Accuracy metrics for the twin (section 6.4).

Why: "how good is the twin?" must be a number. Two numbers:
  - rmse_1step: error of the one-step prediction (the Kalman innovation), last 720 samples (1 h).
  - rmse_h: error of the *matured* 30-min forecast. Every forecast is stored with its target time;
    when a measurement arrives within ±5 s of that time, (predicted, measured) becomes one error.
    This is the honest "did we predict 30 minutes ahead correctly?" score.
Both use bounded deques so memory never grows during long runs.
"""

from __future__ import annotations

import math
from collections import deque


class RollingRMSE:
    """Root-mean-square of the last `maxlen` errors."""

    def __init__(self, maxlen: int = 720) -> None:
        self._sq: deque[float] = deque(maxlen=maxlen)

    def add(self, err: float) -> None:
        """Record one error."""
        self._sq.append(float(err) ** 2)

    @property
    def count(self) -> int:
        """Errors currently in the window."""
        return len(self._sq)

    def value(self) -> float | None:
        """RMSE over the window, or None when empty."""
        if not self._sq:
            return None
        return math.sqrt(sum(self._sq) / len(self._sq))


class MaturedForecastLedger:
    """Stores h-ahead forecasts and scores them when their target time arrives."""

    def __init__(self, h_s: int = 1800, tol_ms: int = 5000, maxlen: int = 360) -> None:
        self.h_ms = int(h_s) * 1000
        self.tol_ms = int(tol_ms)
        self._pending: deque[tuple[int, float]] = deque()  # (target_ts, value), increasing target
        self._rmse = RollingRMSE(maxlen)

    def add(self, issue_ts: int, value: float) -> None:
        """Store the forecast issued at `issue_ts` for `issue_ts + h_s`."""
        self._pending.append((int(issue_ts) + self.h_ms, float(value)))

    def match(self, ts: int, measured: float | None) -> float | None:
        """Return the forecast that matured at `ts` (closest within ±tol) and record its error.

        Forecasts whose target is already more than `tol` in the past are dropped. With a null
        measurement the matched forecast is still returned but no error is recorded.
        """
        ts = int(ts)
        while self._pending and self._pending[0][0] < ts - self.tol_ms:
            self._pending.popleft()
        best_i, best_d = None, None
        for i, (target, _v) in enumerate(self._pending):
            if target > ts + self.tol_ms:
                break
            d = abs(target - ts)
            if best_d is None or d < best_d:
                best_i, best_d = i, d
        if best_i is None:
            return None
        predicted = self._pending[best_i][1]
        for _ in range(best_i + 1):  # consume it and anything older
            self._pending.popleft()
        if measured is not None:
            self._rmse.add(predicted - float(measured))
        return predicted

    def rmse(self) -> float | None:
        """RMSE of the matured forecasts in the window."""
        return self._rmse.value()

    @property
    def count(self) -> int:
        """Number of matured pairs in the window (`n_h`)."""
        return self._rmse.count

    @property
    def pending(self) -> int:
        """Forecasts waiting to mature."""
        return len(self._pending)
