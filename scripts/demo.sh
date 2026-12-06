#!/usr/bin/env bash
# One-command demo (mode A): start the containers, run sim + twin + recorder on this host, print the URLs
# and follow the twin log. Ctrl-C stops the three Python processes (containers keep running: `make down`).
# Env: SPEED (default 10), MODE (default twin).
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -d .venv/Scripts ]; then BIN=.venv/Scripts; else BIN=.venv/bin; fi
SPEED="${SPEED:-10}"
MODE="${MODE:-twin}"
LOGDIR="data/runs/demo-$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$LOGDIR"

echo "== starting containers (make up)"
make up

pids=()
cleanup() {
  echo; echo "== stopping sim, twin, recorder"
  for p in "${pids[@]}"; do kill "$p" 2>/dev/null || true; done
  wait 2>/dev/null || true
}
trap cleanup EXIT INT TERM

"$BIN/ghdt-recorder" > "$LOGDIR/recorder.log" 2>&1 & pids+=($!)
"$BIN/ghdt-twin" > "$LOGDIR/twin.log" 2>&1 & pids+=($!)
sleep 2
"$BIN/ghdt-sim" --speed "$SPEED" --mode "$MODE" --start now > "$LOGDIR/sim.log" 2>&1 & pids+=($!)

cat <<MSG

== demo running (sim speed ${SPEED}x, mode ${MODE}); logs in ${LOGDIR}
   Node-RED dashboard : http://localhost:1880/dashboard
   Grafana dashboard  : http://localhost:3000/d/greenhouse-dt   (admin/admin to edit; anonymous view)
   Node-RED editor    : http://localhost:1880
   InfluxDB           : http://localhost:8086
   Press Ctrl-C to stop.

MSG
tail -n +1 -f "$LOGDIR/twin.log"
