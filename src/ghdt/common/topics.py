"""MQTT topic names (contract 5.4), built from the team id.

Why: topic strings are typed in many places (edge, twin, recorder, Node-RED). One class
means a typo is impossible and the prefix `course/{TEAM_ID}/greenhouse` stays consistent.
"""

from __future__ import annotations


class Topics:
    """All topics for one team. Example: `Topics("gh-x7k2q").telemetry`."""

    def __init__(self, team_id: str) -> None:
        self.team_id = team_id
        self.prefix = f"course/{team_id}/greenhouse"
        p = self.prefix
        self.telemetry = f"{p}/telemetry"
        self.cmd = f"{p}/cmd"
        self.state = f"{p}/state"
        self.status = f"{p}/status"
        self.alarm = f"{p}/alarm"
        self.predict = f"{p}/twin/predict"
        self.twin_status = f"{p}/twin/status"
        self.whatif_req = f"{p}/twin/whatif/req"
        self.whatif_res = f"{p}/twin/whatif/res"
        self.sim_env = f"{p}/sim/env"
        self.sim_truth = f"{p}/sim/truth"

    def all(self) -> dict[str, str]:
        """Return `{attribute_name: topic}` for every topic."""
        return {k: v for k, v in vars(self).items() if k not in ("team_id", "prefix")}
