"""Latency measurement of the live loop (T10): `python -m ghdt.experiments.latency --n 100`.

Why: a digital twin is only useful if it keeps up with the device. We measure, with wall-clock times
taken by one observer client on the same machine (so no clock offsets between hosts; message `ts` is sim
time and is not used, since the sim stamps a sample with the end of its 1-s step):
  - L1: telemetry received -> the twin's `twin/predict` for the same `seq` received
        (MQTT hop to the twin + Kalman/forecast/control work + MQTT hop back);
  - L2: a `cmd` published -> the edge's `state` with that `last_cmd.id` received (command round trip).
It starts its own `ghdt-sim --speed 1 --start now --mode manual` and `ghdt-twin` on a private team id
(needs the broker from `make up`), and writes `report/tables/latency.md`.
"""

from __future__ import annotations

import argparse
import json
import os
import statistics
import subprocess
import sys
import threading
import time
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "report" / "tables" / "latency.md"


def _bin(name: str) -> str:
    folder = Path(sys.executable).parent
    for cand in (folder / f"{name}.exe", folder / name):
        if cand.exists():
            return str(cand)
    return name


def summarize(xs: list[float]) -> dict:
    """mean / p50 / p95 / max in ms."""
    if not xs:
        return {"n": 0, "mean": float("nan"), "p50": float("nan"), "p95": float("nan"), "max": float("nan")}
    s = sorted(xs)
    p95 = s[min(len(s) - 1, int(round(0.95 * (len(s) - 1))))]
    return {"n": len(s), "mean": statistics.fmean(s), "p50": statistics.median(s), "p95": p95, "max": s[-1]}


def measure(n: int, speed: float = 1.0, team: str | None = None) -> dict[str, list[float]]:
    """Run sim + twin and collect L1 and L2 samples (ms)."""
    import paho.mqtt.client as mqtt

    from ghdt.common.settings import Settings
    from ghdt.common.topics import Topics

    team = team or f"gh-lat{uuid.uuid4().hex[:6]}"
    s = Settings.load()
    t = Topics(team)
    env = {**os.environ, "TEAM_ID": team}
    tel_rx: dict[int, float] = {}
    l1: list[float] = []
    l2: list[float] = []
    pending: dict[str, float] = {}
    lock = threading.Lock()

    def on_message(_c, _u, m):  # noqa: ANN001
        now = time.time()
        msg = json.loads(m.payload)
        with lock:
            if m.topic == t.telemetry:
                tel_rx[msg["seq"]] = now
            elif m.topic == t.predict and msg.get("seq") in tel_rx:
                l1.append((now - tel_rx.pop(msg["seq"])) * 1000)
            elif m.topic == t.state and msg.get("last_cmd"):
                sent = pending.pop(msg["last_cmd"]["id"], None)
                if sent is not None:
                    l2.append((now - sent) * 1000)

    obs = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2)
    obs.on_message = on_message
    obs.connect(s.mqtt_host, s.mqtt_port)
    obs.subscribe([(t.telemetry, 0), (t.predict, 0), (t.state, 1)])
    obs.loop_start()
    duration = int(n * 5 / speed) + 30
    procs = [
        subprocess.Popen(
            [_bin("ghdt-twin"), "--log-level", "WARNING", "--duration-s", str(duration + 5)], env=env
        ),
        subprocess.Popen(
            [
                _bin("ghdt-sim"),
                "--speed",
                str(speed),
                "--start",
                "now",
                "--mode",
                "manual",
                "--duration-s",
                str(duration),
                "--log-level",
                "WARNING",
            ],
            env=env,
        ),
    ]
    try:
        time.sleep(3)
        for i in range(n):
            cid = f"lat-{i:04d}"
            cmd = {"v": 1, "id": cid, "src": "cli", "ts": int(time.time() * 1000), "set": {"fan": i % 2}}
            with lock:
                pending[cid] = time.time()
            obs.publish(t.cmd, json.dumps(cmd), qos=1)
            time.sleep(max(0.2, 5 / speed / 2))
        deadline = time.time() + max(10, n * 5 / speed)
        while time.time() < deadline and len(l1) < n:
            time.sleep(0.5)
    finally:
        for p in procs:
            p.terminate()
        for p in procs:
            try:
                p.wait(10)
            except subprocess.TimeoutExpired:
                p.kill()
        obs.loop_stop()
        obs.disconnect()
    return {"L1": l1[:n], "L2": l2[:n]}


def write_table(res: dict[str, list[float]], speed: float, path: Path = OUT) -> str:
    """Write the markdown table and return it."""
    names = {
        "L1": "telemetry received -> `twin/predict` (same seq) received",
        "L2": "`cmd` published -> `state` with that id received",
    }
    lines = [
        "# Loop latency (ms)",
        "",
        f"Mode A (Python edge), local Mosquitto, sim speed {speed:g}, one observer client on the same host.",
        "",
        "| metric | what | n | mean | p50 | p95 | max |",
        "|---|---|---|---|---|---|---|",
    ]
    for k, label in names.items():
        sm = summarize(res[k])
        lines.append(
            f"| {k} | {label} | {sm['n']} | {sm['mean']:.1f} | {sm['p50']:.1f} | {sm['p95']:.1f} | "
            f"{sm['max']:.1f} |"
        )
    lines += ["", "Expected locally: L1 < 50 ms, L2 < 200 ms. Mode B (Wokwi via HiveMQ) is measured in T12."]
    text = "\n".join(lines) + "\n"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return text


def main(argv: list[str] | None = None) -> None:
    """CLI entry point."""
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--n", type=int, default=100)
    p.add_argument("--speed", type=float, default=1.0)
    p.add_argument("--out", default=str(OUT))
    a = p.parse_args(argv)
    res = measure(a.n, a.speed)
    print(write_table(res, a.speed, Path(a.out)))


if __name__ == "__main__":
    main()
