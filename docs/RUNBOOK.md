# Runbook: defence day

## The day before

- [ ] `git pull`; `.env` present with your team's `TEAM_ID` (not `gh-change-me`).
- [ ] Docker Desktop starts; `docker info` works.
- [ ] `make release-check` ends with `RELEASE CHECK OK` (about 5 to 10 min; needs internet only for the first
      firmware build).
- [ ] Wokwi project saved in your account with the current bundle (`make fw-pack`), so you do not paste files
      live. Check `broker.hivemq.com` is reachable from the room's network, or plan mode A only.
- [ ] Demo video recorded (`report/video_script.md`) and on a USB stick, in case live demo fails.
- [ ] Slides from `report/slides_outline.md`; everyone has read `report/qa.md`.

## 15 minutes before

1. Start Docker Desktop, then `make up` (waits until all four containers are healthy).
2. `make demo` (default 10x speed, twin mode). Wait 1 minute so Grafana has data.
3. Open the tabs: Node-RED <http://localhost:1880/dashboard>, Grafana <http://localhost:3000> (dashboard
   "greenhouse-dt", last 1 h), wokwi.com project, the slides.
4. Optional, mode B: `make bridge-on`, then in another terminal `make sim-external`, start the Wokwi project
   built with `--source plant`.

## During the demo (follow the video script)

Live values → manual command → measured vs predicted in Grafana → switch to twin mode and show the decision
reason → what-if → stop the twin (Ctrl-C) to show `TWIN_OFFLINE` and fallback → restart with `make twin`.

## Troubleshooting

| Symptom | Fix |
|---|---|
| `make up` fails, "Cannot connect to the Docker daemon" | Start Docker Desktop, wait until it says running, retry. |
| "port is already allocated" (1883, 8086, 3000, 1880) | Another broker/Grafana is running: stop it (`netstat -ano \| findstr :1883` on Windows, `lsof -i :1883` elsewhere) or `make down` an old stack. |
| Node-RED dashboard blank or topics wrong | `make flows` then `docker compose restart nodered`; check `TEAM_ID` in `.env` matches the one the sim uses. |
| Grafana shows "No data" | Time range: set "Last 1 hour" (demo starts at the current time); check `make demo` is running and the `team` variable matches. Restart the recorder if InfluxDB was restarted. |
| Grafana error "more than one provisioned dashboard" | Remove the old volume: `make down`, `docker volume rm ghdt_grafana-data`, `make up`. |
| No predictions, telemetry arrives | Twin not running or crashed: see `data/runs/demo-*/twin.log`; start `make twin`. |
| `TWIN_OFFLINE` keeps firing | Twin stopped or on another `TEAM_ID`; restart it with the same `.env`. |
| HiveMQ unreachable (room network blocks 1883) | Skip mode B; run mode A only and show the Wokwi standalone run (mode C) or the video. |
| Wokwi: "WiFi connecting..." forever | Reload the page; Wokwi's `Wokwi-GUEST` network needs a moment. Check the TEAM_ID in the bundle. |
| `make` not found on Windows | Use Git Bash with GNU make on the PATH (see `CLAUDE.md`). |
| Python errors after `git pull` | `make setup` again (reinstalls the package). |
| Paths with spaces break a command | Quote the path; the repo lives in `.../Smart Green House`. |

## After the defence

`make down` (data volumes stay; `docker compose down -v` deletes them).
