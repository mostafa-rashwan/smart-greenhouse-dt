# Node-RED Dashboard 2 (T09)

`flows.json` is generated: edit `build_flows.py`, then `make flows` and `docker compose restart nodered`.
Changes made in the Node-RED editor are overwritten by the next `make flows`.

Open `http://localhost:1880/dashboard` (pages: Live, Control, Twin, What-if, Alarms).

## Manual checklist (run with `make up`, then `ghdt-twin` and `ghdt-sim --mode twin`)

1. **Live**: before any telemetry the Data status box says it is waiting; then it shows the time of the last
   reading and that the data is simulated. Stop the simulator: after 20 s the box says the values are old.
   While it runs, the 4 gauges move every 5 s; the 4 charts grow; Edge and Twin show `online`.
2. **Control**: toggle Fan. Within one 5-s sample the switch stays in the new position (set back from `state`),
   Mode changes to `manual`, Ack shows `dash-xxxxxx: accepted`, and the Live temperature curve bends.
3. **Control**: choose `twin` in Mode. Ack shows the mode command; twin commands (`tw-xxxxxx`) follow when needed.
4. **Twin**: measured and twin estimate overlap; the forecast trajectory is redrawn on every message;
   "RMSE 30-min" appears after 30 simulated minutes; "Last decision" shows the controller's reason.
5. **What-if**: set Fan on, press Run. The chart shows the scenario and baseline curves and the result text
   gives both end temperatures (answer in well under 1 s). With `ghdt-twin` stopped, the text says after about
   10 s that no answer came.
6. **Alarms**: a `crit` alarm shows a red toast and a new table row (e.g. heat the plant above 35 °C).

Verified on 2026-12-06: steps 1 to 5 in the in-app browser (step 6 table and toast via the unit test of the
alarm function).
