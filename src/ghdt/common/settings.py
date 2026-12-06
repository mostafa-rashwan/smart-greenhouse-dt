"""Runtime settings loaded from environment variables and an optional `.env` file.

Why: every process (sim, twin, recorder) needs the same broker, team id and InfluxDB
details. Keeping them in one frozen dataclass avoids copy-pasted `os.getenv` calls.
The `.env` parser is tiny on purpose so we need no extra dependency.
"""

from __future__ import annotations

import os
from dataclasses import dataclass, fields
from pathlib import Path

DEFAULTS: dict[str, str] = {
    "TEAM_ID": "gh-change-me",
    "MQTT_HOST": "localhost",
    "MQTT_PORT": "1883",
    "INFLUX_URL": "http://localhost:8086",
    "INFLUX_ORG": "course",
    "INFLUX_BUCKET": "greenhouse",
    "INFLUX_TOKEN": "dev-token-change-me",
    "INFLUX_ADMIN_USER": "admin",
    "INFLUX_ADMIN_PASSWORD": "adminadmin",
    "SIM_SPEED": "1",
    "SIM_SEED": "42",
    "SIM_START": "2026-06-15T06:00:00Z",
    "HORIZON_S": "1800",
}


def parse_env_file(path: Path) -> dict[str, str]:
    """Parse `KEY=VALUE` lines; ignore blanks, comments and surrounding quotes."""
    out: dict[str, str] = {}
    if not path.is_file():
        return out
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
            value = value[1:-1]
        out[key.strip()] = value
    return out


@dataclass(frozen=True)
class Settings:
    """All runtime configuration. Field names are the lower-case env names."""

    team_id: str
    mqtt_host: str
    mqtt_port: int
    influx_url: str
    influx_org: str
    influx_bucket: str
    influx_token: str
    influx_admin_user: str
    influx_admin_password: str
    sim_speed: float
    sim_seed: int
    sim_start: str
    horizon_s: int

    @classmethod
    def load(cls, env_file: str | Path | None = ".env") -> Settings:
        """Build settings: defaults < `.env` file < real environment variables."""
        merged = dict(DEFAULTS)
        if env_file is not None:
            merged.update({k: v for k, v in parse_env_file(Path(env_file)).items() if k in DEFAULTS})
        merged.update({k: os.environ[k] for k in DEFAULTS if k in os.environ})
        kwargs = {}
        for f in fields(cls):
            raw = merged[f.name.upper()]
            kwargs[f.name] = {"int": int, "float": float}.get(str(f.type), str)(raw)
        return cls(**kwargs)
