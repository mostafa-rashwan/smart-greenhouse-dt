"""CSV log: one file per topic per run under `data/runs/<run_start>/`.

Why: a plain-file copy of everything on the bus, independent of InfluxDB, for the report figures and
for debugging. Nested objects are flattened (`act.fan` -> `act_fan`); lists and other objects (e.g.
`traj`, `decision`) are stored as compact JSON text. The column set is fixed by the first message of
each topic; later unknown keys are dropped, missing ones left empty.
"""

from __future__ import annotations

import csv
import json
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]


def flatten(msg: dict) -> dict:
    """Flatten one level of nested dicts; JSON-encode lists and deeper objects."""
    out: dict[str, object] = {}
    for k, v in msg.items():
        if isinstance(v, dict) and k in ("act", "last_cmd", "params"):
            for kk, vv in v.items():
                out[f"{k}_{kk}"] = json.dumps(vv) if isinstance(vv, (dict, list)) else vv
        elif isinstance(v, (dict, list)):
            out[k] = json.dumps(v, separators=(",", ":"))
        else:
            out[k] = v
    return out


class CsvLog:
    """Appends flattened payloads to `<run_dir>/<topic suffix with / -> _>.csv`."""

    def __init__(self, base: Path | None = None, run_start: datetime | None = None) -> None:
        stamp = (run_start or datetime.now(UTC)).strftime("%Y%m%dT%H%M%SZ")
        self.dir = (base or ROOT / "data" / "runs") / stamp
        self.dir.mkdir(parents=True, exist_ok=True)
        self._files: dict[str, tuple[object, csv.DictWriter]] = {}

    def write(self, name: str, msg: dict) -> None:
        """Append one row to the topic's CSV."""
        row = flatten(msg)
        if name not in self._files:
            f = (self.dir / f"{name.replace('/', '_')}.csv").open("w", newline="", encoding="utf-8")
            w = csv.DictWriter(f, fieldnames=list(row.keys()), extrasaction="ignore")
            w.writeheader()
            self._files[name] = (f, w)
        f, w = self._files[name]
        w.writerow({k: ("" if v is None else v) for k, v in row.items()})

    def flush(self) -> None:
        """Flush all open files."""
        for f, _ in self._files.values():
            f.flush()  # type: ignore[attr-defined]

    def close(self) -> None:
        """Close all files."""
        for f, _ in self._files.values():
            f.close()  # type: ignore[attr-defined]
        self._files.clear()
