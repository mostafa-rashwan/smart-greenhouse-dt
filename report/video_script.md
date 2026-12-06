# Demo video script (4 minutes)

Record at 1080p. Before recording: `make up`, `.env` with your `TEAM_ID`, browser tabs open on Node-RED
(<http://localhost:1880/dashboard>), Grafana (<http://localhost:3000>, dashboard "greenhouse-dt", last 1 h) and
wokwi.com. Start the live loop at 10x so changes are visible: `SPEED=10 MODE=rule make demo`.

| Time | Shot | Action on screen | Narration |
|---|---|---|---|
| 0:00–0:20 | Title slide, then architecture figure | none | "This is our smart greenhouse digital twin. A simulated greenhouse, an ESP32 edge, MQTT, and a twin that predicts temperature 30 minutes ahead." |
| 0:20–0:50 | Wokwi circuit | Start the simulation; point at DHT22s, relays, OLED; serial monitor shows telemetry lines | "This is the real ESP32 firmware running in Wokwi. Every five seconds it publishes telemetry over MQTT. Nothing was bought; the wiring matches our schematic." |
| 0:50–1:20 | Node-RED live page | Show gauges updating; switch the fan from the dashboard; the mode changes to manual | "The dashboard shows live values. A manual command goes to the edge, which confirms it in its retained state." |
| 1:20–2:00 | Grafana | Measured vs twin estimate vs forecast-made-30-minutes-ago; RMSE panel | "The orange line is what the twin predicted half an hour ago. Its live error stays under one degree on our validation day." |
| 2:00–2:40 | Node-RED twin page | Set mode = twin; wait for a command; show the decision reason, e.g. "T_off(+30m)=29.4 > 29.0" | "In twin mode the model takes over. It turns the fan on before the air reaches 30 degrees, because its forecast says it will." |
| 2:40–3:10 | Node-RED what-if page | Ask "heater ON, 30 min"; show predicted curve vs baseline | "What-if: the twin simulates the heater without touching the greenhouse." |
| 3:10–3:40 | Terminal + Node-RED alarms | Stop the twin process (Ctrl+C in its terminal); within 30 s (sim) TWIN_OFFLINE appears and fallback is true; restart the twin; fallback clears | "If the twin dies, the edge notices within 30 seconds and falls back to its own safe rules. When the twin returns, it takes over again." |
| 3:40–4:00 | Results slide (KPI figure) | none | "On identical weather, predictive control cut time outside the comfort band from 931 to 109 degree-minutes and halved switching. Thank you." |

Numbers in the narration: `report/tables/calib_metrics.md` (E5 0.785 °C), `report/tables/exp_kpis.md`
(931 → 109). Re-check them if the tables are regenerated.
