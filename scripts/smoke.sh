#!/usr/bin/env bash
# 60-second smoke check for the day of the defence: containers healthy, dashboards reachable, and a short
# live run (sim at 10x in twin mode + twin) produces telemetry, predictions and the twin's log lines.
set -uo pipefail
cd "$(dirname "$0")/.."
if [ -d .venv/Scripts ]; then BIN=.venv/Scripts; else BIN=.venv/bin; fi
LOG="$(mktemp -d)"
fail=0
check() { if eval "$2" > /dev/null 2>&1; then echo "PASS  $1"; else echo "FAIL  $1"; fail=1; fi; }

check "docker running"            "docker info"
check "mosquitto healthy"         "docker compose ps mosquitto --format '{{.Health}}' | grep -q healthy"
check "influxdb /health"          "curl -fs http://localhost:8086/health"
check "grafana /api/health"       "curl -fs http://localhost:3000/api/health"
check "grafana dashboard"         "curl -fs -u admin:admin http://localhost:3000/api/dashboards/uid/greenhouse-dt"
check "node-red dashboard"        "curl -fs http://localhost:1880/dashboard"

"$BIN/ghdt-twin" --duration-s 50 > "$LOG/twin.log" 2>&1 &
sleep 2
"$BIN/ghdt-sim" --speed 10 --mode twin --start now --duration-s 45 > "$LOG/sim.log" 2>&1
sleep 4
tel=$(grep -o '"telemetry": [0-9]*' "$LOG/sim.log" | tail -1 | grep -o '[0-9]*$')
pred=$(grep -c " T=" "$LOG/twin.log")
echo "      telemetry sent: ${tel:-0}, twin predictions: ${pred:-0}"
check "sim published >= 80 telemetry"  "[ ${tel:-0} -ge 80 ]"
check "twin answered >= 80 samples"    "[ ${pred:-0} -ge 80 ]"
check "no errors in twin log"          "! grep -q ' ERROR ' '$LOG/twin.log'"
echo "logs: $LOG"
[ $fail -eq 0 ] && echo "SMOKE OK" || echo "SMOKE FAILED"
exit $fail
