"""The digital twin engine: telemetry in -> estimate, forecasts, commands and alarms out (no MQTT here).

Why: keeping all twin logic in one plain class (no network) lets the same code run live (service.py),
in offline experiments (calib E6) and in unit tests. For every telemetry sample it:
  1. drops duplicates / out-of-order samples (by `ts`); if the clock jumps far back, the device or simulator
     was restarted, so the twin starts again from a clean state instead of ignoring it for hours;
  2. runs the Kalman filter (predict with the previous sample's inputs over the real `ts` gap, then
     correct with the measured temperature) -> `t_est`, one-step error;
  3. updates the outdoor/light assumptions and forecasts 30 min ahead twice: with everything off
     (`t_pred_h_off`, the controller's decision variable) and the expected course (`t_pred_h`, `traj`):
     with `forecast.policy_aware` the actuators follow the active controller inside the horizon (the
     edge's rule hysteresis in `rule` mode or fallback, a copy of our own controller in `twin` mode),
     otherwise (and in `manual` mode) they are held;
  4. scores forecasts issued 30 min ago against this sample (matured-forecast ledger) -> `rmse_h`;
  5. in twin mode (and not in edge fallback) asks the predictive controller what the actuators should
     be and sends a command only when that differs from what the edge reports and no command is pending;
  6. raises FORECAST_OVERHEAT / FORECAST_FROST alarms at most every 10 min.
The engine never sees the simulator's truth; it only reads telemetry and state, like a real twin.
"""

from __future__ import annotations

import copy
import logging
from datetime import UTC, datetime
from pathlib import Path

from ghdt.common.ids import new_id
from ghdt.common.schemas import validate
from ghdt.twin.controller import PredictiveController
from ghdt.twin.forecast import ExogenousEstimator, forecast, forecast_policy, rule_policy
from ghdt.twin.kf import ScalarKF
from ghdt.twin.metrics import MaturedForecastLedger, RollingRMSE
from ghdt.twin.model import PARAMS_PATH, ModelParams, load_config, step_zoh
from ghdt.twin.whatif import Snapshot, run_whatif

# Light the grow lamp adds at 100 % duty, as seen by the BH1750 (device spec, section 6.1 sensor table).
# Used to remove the lamp's own light from the "all off" forecast and from the grow-light decision.
GROW_LUX_FULL = 8000.0
ACT_KEYS = ("fan", "heater", "pump", "grow")
RESTART_MS = 60_000  # a sample older than the last one by more than this means the time line restarted

log = logging.getLogger(__name__)


def _hour_utc(ts_ms: int) -> int:
    return datetime.fromtimestamp(ts_ms / 1000, UTC).hour


class TwinEngine:
    """Implements `TwinProtocol`: `on_telemetry`, `on_state`, `whatif`."""

    def __init__(self, params_path: str | Path = PARAMS_PATH, validate_out: bool = True) -> None:
        cfg = load_config(params_path)
        self.cfg = cfg
        self.p = ModelParams(**cfg["params"])
        self.h_s = int(cfg.get("horizon_s", 1800))
        self.step_s = int(cfg.get("step_s", 60))
        self.validate_out = validate_out
        self.reset()

    def reset(self) -> None:
        """Forget everything learned from telemetry (used at start and when the device's clock restarts)."""
        cfg = self.cfg
        self.kf = ScalarKF(self.p, q=cfg["kf"]["q"], r=cfg["kf"]["r"])
        self.est = ExogenousEstimator(clear_sky=bool(cfg.get("forecast", {}).get("clear_sky", False)))
        self.ledger = MaturedForecastLedger(h_s=self.h_s, maxlen=360)
        self.rmse1 = RollingRMSE(maxlen=720)
        self.ctrl = PredictiveController(cfg["controller"])
        self.last_ts: int | None = None
        self.prev_inputs: tuple[float, float, float, float] | None = None
        self.known_act: dict[str, int] = {k: 0 for k in ACT_KEYS}
        self.pending: tuple[str, int] | None = None  # (cmd id, sent ts)
        self.last_decision: dict | None = None
        self.last_alarm: dict[str, int] = {}
        self.last_predict: dict | None = None
        self.last_cmd_ts: int | None = None

    # ------------------------------------------------------------------ inputs
    def on_state(self, state: dict) -> None:
        """Remember the edge's effective actuators and clear the pending command when acknowledged."""
        act = state.get("act") or {}
        self.known_act.update({k: int(act[k]) for k in ACT_KEYS if k in act})
        last = state.get("last_cmd")
        if self.pending is not None and last and last.get("id") == self.pending[0]:
            self.pending = None

    def on_telemetry(self, tel: dict) -> tuple[dict | None, list[dict], list[dict]]:
        """Process one telemetry payload; return (predict, cmds, alarms). Duplicates give (None, [], [])."""
        ts, seq = int(tel["ts"]), int(tel.get("seq", -1))
        if self.last_ts is not None and ts <= self.last_ts:
            if self.last_ts - ts <= RESTART_MS:
                return None, [], []
            log.warning("telemetry clock went back %.0f s: restarting the twin", (self.last_ts - ts) / 1000)
            self.reset()
        dt = None if self.last_ts is None else (ts - self.last_ts) / 1000.0
        self.last_ts = ts
        act = {k: int(tel["act"].get(k, 0)) for k in ACT_KEYS}
        self.known_act = dict(act)
        temp, t_out, lux = tel.get("temp"), tel.get("t_out"), float(tel.get("lux") or 0.0)

        # 1-2: Kalman filter.
        if dt is not None and self.prev_inputs is not None:
            self.kf.predict(dt, self.prev_inputs)
        t_prior = self.kf.x_prior
        innov = self.kf.update(temp)
        if innov is not None:
            self.rmse1.add(innov)
        if self.kf.x is None:  # no temperature seen yet: nothing to estimate
            return None, [], []
        t_est = float(self.kf.x)

        # 3: exogenous assumptions and forecasts.
        self.est.update(ts, t_out, lux)
        if not self.est.ready:  # outdoor sensor never seen: assume no indoor/outdoor difference
            self.est.update(ts, t_est, None)
        t_out_now = self.est.t_out_at(ts)
        self.prev_inputs = (float(act["fan"]), float(act["heater"]), t_out_now, lux)
        grow_lux = GROW_LUX_FULL * act["grow"] / 100.0
        traj_off = forecast(
            t_est, ts, {}, self.est, self.p, h_s=self.h_s, step_s=self.step_s, lux_offset=-grow_lux
        )
        f_off = traj_off[-1][1]
        twin_active = tel.get("mode") == "twin" and not tel.get("fallback")

        # 5: predictive control.
        cmds: list[dict] = []
        if (
            self.pending is not None
            and ts - self.pending[1] > self.cfg["controller"]["pending_timeout_s"] * 1000
        ):
            self.pending = None
        if twin_active and self.pending is None:  # one command at a time: decide again once it is settled
            desired, reasons = self.ctrl.decide(
                ts,
                t_est,
                f_off,
                float(tel.get("soil") or 0.0),
                max(0.0, lux - grow_lux),
                _hour_utc(ts),
                self.known_act,
            )
            diff = {k: v for k, v in desired.items() if v != self.known_act.get(k)}
            if diff:
                reason = "; ".join(f"{k}: {reasons[k]}" for k in diff if k in reasons) or "controller"
                decision = {**diff, "reason": reason}
                cmd = {"v": 1, "id": new_id("tw"), "src": "twin", "ts": ts, "set": diff, "decision": decision}
                self.pending = (cmd["id"], ts)
                self.last_decision = decision
                self.last_cmd_ts = ts
                cmds.append(cmd)

        # 3b: expected course over the horizon (after the controller has decided for this sample).
        policy = self._policy(tel.get("mode"), twin_active, float(tel.get("soil") or 0.0), grow_lux)
        if policy is None:
            traj = forecast(t_est, ts, act, self.est, self.p, h_s=self.h_s, step_s=self.step_s)
        else:
            start_act = (self.ctrl.last_value or act) if twin_active else act  # controller's wish
            traj = forecast_policy(
                t_est,
                ts,
                start_act,
                self.est,
                self.p,
                policy,
                h_s=self.h_s,
                step_s=self.step_s,
                grow_lux_full=GROW_LUX_FULL,
            )
        f_cur = traj[-1][1]

        # 4: matured forecast for this instant, then store the new one.
        for_now = self.ledger.match(ts, temp)
        self.ledger.add(ts, f_cur)

        # 6: forecast alarms.
        alarms = self._forecast_alarms(ts, f_cur)

        predict = {
            "v": 1,
            "ts": ts,
            "seq": max(seq, 0),
            "t_meas": None if temp is None else float(temp),
            "t_est": round(t_est, 3),
            "t_pred_1step": None if t_prior is None else round(float(t_prior), 3),
            "h_s": self.h_s,
            "t_pred_h": round(f_cur, 3),
            "t_pred_h_off": round(f_off, 3),
            "t_pred_h_for_now": None if for_now is None else round(for_now, 3),
            "rmse_1step": _r(self.rmse1.value()),
            "rmse_h": _r(self.ledger.rmse()),
            "n_h": self.ledger.count,
            "traj": [[int(t), round(v, 3)] for t, v in traj],
            "params": self.p.as_dict(),
            "decision": self.last_decision,
        }
        if self.validate_out:
            validate("predict", predict)
            for c in cmds:
                validate("cmd", c)
            for a in alarms:
                validate("alarm", a)
        self.last_predict = predict
        return predict, cmds, alarms

    def _policy(self, mode: str | None, twin_active: bool, soil: float, grow_lux: float):  # noqa: ANN202
        """Control policy assumed inside the forecast horizon (None = actuators held)."""
        fc = self.cfg.get("forecast", {})
        if not fc.get("policy_aware", False) or mode not in ("rule", "twin"):
            return None
        if not twin_active:  # rule mode, or twin mode in edge fallback (the edge runs its rules)
            return rule_policy(fc["rule"])
        ctrl = copy.deepcopy(self.ctrl)
        est, p, h_s = self.est, self.p, self.h_s

        def pol(t: float, a: dict, ts_mid: int) -> dict:
            natural = max(0.0, est.lux_at(ts_mid) - grow_lux)
            # all-off 30-min forecast from the predicted state, as one exact step with mid-horizon outdoor T
            f_off = step_zoh(t, h_s, 0.0, 0.0, est.t_out_at(ts_mid + h_s * 500), natural, p)
            want, _ = ctrl.decide(ts_mid, t, f_off, soil, natural, _hour_utc(ts_mid), a)
            return want

        return pol

    def _forecast_alarms(self, ts: int, f_cur: float) -> list[dict]:
        ac = self.cfg["controller"]["alarms"]
        out = []
        checks = [
            (
                "FORECAST_OVERHEAT",
                f_cur > ac["forecast_overheat_c"],
                f"T(+30m)={f_cur:.1f} > {ac['forecast_overheat_c']}",
            ),
            (
                "FORECAST_FROST",
                f_cur < ac["forecast_frost_c"],
                f"T(+30m)={f_cur:.1f} < {ac['forecast_frost_c']}",
            ),
        ]
        for code, hit, msg in checks:
            last = self.last_alarm.get(code)
            if hit and (last is None or ts - last >= ac["rate_limit_s"] * 1000):
                self.last_alarm[code] = ts
                out.append(
                    {
                        "v": 1,
                        "ts": ts,
                        "src": "twin",
                        "code": code,
                        "severity": "warn",
                        "value": round(f_cur, 2),
                        "msg": msg,
                    }
                )
        return out

    # ------------------------------------------------------------------ what-if
    def snapshot(self) -> Snapshot:
        """Copy of what a what-if needs (raises if no telemetry has been processed yet)."""
        if self.kf.x is None or self.last_ts is None or not self.est.ready:
            raise ValueError("twin has no state yet")
        return Snapshot(self.last_ts, float(self.kf.x), dict(self.known_act), self.p, self.est, self.step_s)

    def whatif(self, req: dict) -> dict:
        """Answer a `twin/whatif/req` with baseline and scenario trajectories (no state change)."""
        res = run_whatif(self.snapshot(), req)
        if self.validate_out:
            validate("whatif_res", res)
        return res


def _r(x: float | None) -> float | None:
    return None if x is None else round(float(x), 4)
