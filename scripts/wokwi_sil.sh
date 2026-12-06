#!/usr/bin/env bash
# wokwi_sil.sh: mode B, software-in-the-loop. The REAL ESP32 firmware (running on wokwi.com) closes the loop
# with the Python truth plant through MQTT (T12).
# Why: proves that the firmware, not only the Python copy of the edge, works with the twin. Path of a sample:
#   ghdt-sim --edge external  -> sim/env -> local Mosquitto -> bridge -> broker.hivemq.com -> Wokwi ESP32
#   Wokwi ESP32 -> telemetry/state/alarm -> HiveMQ -> bridge -> local Mosquitto -> twin, recorder, dashboards
# This script: checks TEAM_ID, starts the stack and the bridge, packs the firmware bundle with
# SENSOR_SOURCE=SRC_PLANT, starts sim (external edge, speed 1) + twin + recorder, prints what to do on wokwi.com,
# then waits. Ctrl-C stops the three Python processes and removes the bridge.
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -d .venv/Scripts ]; then BIN=.venv/Scripts; else BIN=.venv/bin; fi

TEAM_ID=$(grep -E '^TEAM_ID=' .env 2>/dev/null | cut -d= -f2- | tr -d '\r' || true)
if [ -z "$TEAM_ID" ] || [ "$TEAM_ID" = "gh-change-me" ]; then
  echo "Set a unique TEAM_ID in .env first (e.g. TEAM_ID=gh-$(date +%s | tail -c 6)): mode B uses a public broker." >&2
  exit 1
fi

LOGDIR="data/runs/sil-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$LOGDIR"

echo "== make up + bridge to broker.hivemq.com (team $TEAM_ID)"
make up
make bridge-on

echo "== packing firmware bundle (SENSOR_SOURCE=SRC_PLANT)"
"$BIN/python" firmware/tools/pack_wokwi.py --source plant

pids=()
cleanup() {
  echo; echo "== stopping sim, twin, recorder; removing the bridge"
  for p in "${pids[@]}"; do kill "$p" 2>/dev/null || true; done
  wait 2>/dev/null || true
  make bridge-off || true
}
trap cleanup EXIT INT TERM

"$BIN/ghdt-recorder" > "$LOGDIR/recorder.log" 2>&1 & pids+=($!)
"$BIN/ghdt-twin" > "$LOGDIR/twin.log" 2>&1 & pids+=($!)
sleep 2
"$BIN/ghdt-sim" --edge external --speed 1 > "$LOGDIR/sim.log" 2>&1 & pids+=($!)

cat <<MSG

== Running. Logs: $LOGDIR
Now on wokwi.com (see firmware/SIL.md for screenshots to take):
  1. New project -> ESP32 -> Arduino (or open your saved project).
  2. Replace sketch.ino and diagram.json with the files in firmware/wokwi_bundle/, add every other .h/.cpp file,
     paste libraries.txt into the Library Manager's libraries.txt.
  3. Press Start. The serial monitor must show "source PLANT", "MQTT connected", then "tel seq=..." every 5 s.
Dashboards: Node-RED http://localhost:1880/dashboard   Grafana http://localhost:3000
Then, in another terminal:
  GHDT_INT=1 GHDT_WOKWI=1 .venv/Scripts/python -m pytest tests/integration/test_wokwi_sil.py -q
Ctrl-C here when done.
MSG
wait
