"""Generate `nodered/flows.json`: the Node-RED Dashboard 2 operator UI (Live, Control, Twin, What-if, Alarms).

Why: hand-edited Node-RED exports are huge and unreviewable. This script builds the flow from small Python
helpers, with stable node ids (hash of a readable key), so the JSON is deterministic, diff-friendly and
testable (tests/unit/test_flows.py). Run `make flows` (or `python nodered/build_flows.py`) after any change.

Topics: Node-RED only substitutes environment variables when a property is exactly `${VAR}`, so the tab
defines one JSONata env var per topic (e.g. T_CMD = "course/" & $env("TEAM_ID") & "/greenhouse/cmd") and every
MQTT node uses `${T_CMD}`. TEAM_ID, MQTT_HOST and MQTT_PORT come from the container environment
(docker-compose.yml); `--host localhost` writes a fixed broker host for a non-Docker Node-RED.
Commands built here always carry `src:"dashboard"` and an id like `dash-1a2b3c`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

OUT = Path(__file__).resolve().parent / "flows.json"

TOPICS = {  # env var -> contract topic suffix (5.4)
    "T_TELEMETRY": "telemetry",
    "T_CMD": "cmd",
    "T_STATE": "state",
    "T_STATUS": "status",
    "T_ALARM": "alarm",
    "T_PREDICT": "twin/predict",
    "T_TWIN_STATUS": "twin/status",
    "T_WHATIF_REQ": "twin/whatif/req",
    "T_WHATIF_RES": "twin/whatif/res",
}


def nid(key: str) -> str:
    """Stable 16-hex node id."""
    return hashlib.sha1(key.encode()).hexdigest()[:16]


TAB = nid("tab")
BROKER = nid("broker")
BASE = nid("ui-base")
THEME = nid("ui-theme")

# --------------------------------------------------------------------------- JavaScript for function nodes
NEW_ID = "const rid = (p) => p + '-' + Math.floor(Math.random() * 0xffffff).toString(16).padStart(6, '0');\n"
TS_NOW = "const ts = flow.get('last_ts') || Date.now();\n"

JS = {
    # telemetry -> 4 gauges, 4 trend charts, outdoor text; remembers the latest message ts for commands
    "telemetry": """
const t = msg.payload;
if (!t || typeof t !== 'object') return null;
flow.set('last_ts', t.ts);
const g = (v) => (v === null || v === undefined) ? null : { payload: v };
const c = (v, name) => (v === null || v === undefined) ? null : { topic: name, payload: v };
const out = t.t_out === null || t.t_out === undefined ? '-' : t.t_out.toFixed(1) + ' °C';
return [g(t.temp), g(t.hum), g(t.soil), g(t.lux),
        c(t.temp, 'indoor T'), c(t.hum, 'indoor RH'), c(t.soil, 'soil'), c(t.lux, 'light'),
        { payload: out }];
""",
    # state -> actuator texts + mode text (Live page)
    "state_live": """
const s = msg.payload;
if (!s || !s.act) return null;
const on = (v) => v ? 'ON' : 'off';
return [{ payload: on(s.act.fan) }, { payload: on(s.act.heater) }, { payload: on(s.act.pump) },
        { payload: s.act.grow + ' %' },
        { payload: s.mode + (s.fallback ? ' (FALLBACK)' : '')
                   + (s.safety && s.safety.length ? ' | safety: ' + s.safety.join(', ') : '') }];
""",
    # state -> controls feedback (widgets have passthru off, so this never re-sends a command) + ack text
    "state_controls": """
const s = msg.payload;
if (!s || !s.act) return null;
const lc = s.last_cmd;
const ack = lc ? (lc.id + ': ' + (lc.accepted ? 'accepted' : 'rejected (' + lc.reason + ')')) : '-';
return [{ payload: s.mode }, { payload: s.act.fan }, { payload: s.act.heater }, { payload: s.act.pump },
        { payload: s.act.grow }, { payload: ack }];
""",
    "status": """
const s = msg.payload;
if (!s || typeof s !== 'object') return null;
return { payload: (s.online ? 'online' : 'OFFLINE') + ' (' + (s.dev || '?') + ')' };
""",
    # mode dropdown -> cmd {mode}
    "mode_cmd": NEW_ID
    + TS_NOW
    + """
const mode = String(msg.payload);
if (!['manual', 'rule', 'twin'].includes(mode)) return null;
return { payload: { v: 1, id: rid('dash'), src: 'dashboard', ts: ts, mode: mode } };
""",
    # switch / slider (msg.topic = actuator) -> cmd {set}
    "set_cmd": NEW_ID
    + TS_NOW
    + """
const key = msg.topic;
if (!['fan', 'heater', 'pump', 'grow'].includes(key)) return null;
let v = Math.round(Number(msg.payload === true ? 1 : msg.payload === false ? 0 : msg.payload));
if (!Number.isFinite(v)) return null;
v = key === 'grow' ? Math.max(0, Math.min(100, v)) : (v ? 1 : 0);
const set = {}; set[key] = v;
return { payload: { v: 1, id: rid('dash'), src: 'dashboard', ts: ts, set: set } };
""",
    # predict -> measured-vs-twin chart (3 series), forecast trajectory (replace), number texts
    "predict": """
const p = msg.payload;
if (!p || typeof p !== 'object') return null;
const f = (v, d) => (v === null || v === undefined) ? '-' : Number(v).toFixed(d);
const series = [];
if (p.t_meas !== null && p.t_meas !== undefined) series.push({ topic: 'measured', payload: p.t_meas });
if (p.t_est !== null && p.t_est !== undefined) series.push({ topic: 'twin estimate', payload: p.t_est });
if (p.t_pred_h_for_now !== null && p.t_pred_h_for_now !== undefined) {
    series.push({ topic: 'predicted 30 min ago', payload: p.t_pred_h_for_now });
}
const traj = (p.traj || []).map(([x, y]) => ({ x: x, y: y, series: 'forecast (current actuators)' }));
const reason = p.decision && p.decision.reason ? p.decision.reason : '-';
return [series, { payload: traj, action: 'replace' },
        { payload: f(p.t_pred_h, 2) + ' °C' }, { payload: f(p.t_pred_h_off, 2) + ' °C' },
        { payload: f(p.rmse_1step, 3) + ' °C' }, { payload: f(p.rmse_h, 3) + ' °C (n=' + (p.n_h || 0) + ')' },
        { payload: reason }];
""",
    # what-if inputs (topic fan/heater/grow/h_s/run) -> request on Run
    "whatif_req": NEW_ID
    + """
const s = flow.get('wi') || { fan: 0, heater: 0, grow: 0, h_s: 1800 };
if (msg.topic === 'run') {
    return { payload: { v: 1, id: rid('wi'), h_s: s.h_s, act: { fan: s.fan, heater: s.heater, grow: s.grow },
                        t_out: null, lux: null } };
}
if (['fan', 'heater'].includes(msg.topic)) s[msg.topic] = msg.payload ? 1 : 0;
else if (msg.topic === 'grow') s.grow = Math.max(0, Math.min(100, Math.round(Number(msg.payload) || 0)));
else if (msg.topic === 'h_s') s.h_s = parseInt(msg.payload, 10) || 1800;
flow.set('wi', s);
return null;
""",
    "whatif_res": """
const r = msg.payload;
if (!r || !r.traj) return null;
const pts = r.traj.map(([x, y]) => ({ x: x, y: y, series: 'scenario' }))
    .concat((r.baseline_traj || []).map(([x, y]) => ({ x: x, y: y, series: 'baseline (current act.)' })));
const d = r.t_end - r.baseline_t_end;
const txt = 'after ' + Math.round(r.h_s / 60) + ' min: ' + r.t_end.toFixed(2) + ' °C vs '
    + r.baseline_t_end.toFixed(2) + ' °C baseline (' + (d >= 0 ? '+' : '') + d.toFixed(2) + ' °C)';
return [{ payload: pts, action: 'replace' }, { payload: txt }];
""",
    # alarm -> table (last 50, newest first) + toast for crit
    "alarm": """
const a = msg.payload;
if (!a || !a.code) return null;
const rows = flow.get('alarms') || [];
rows.unshift({ time: new Date(a.ts).toISOString().replace('T', ' ').slice(0, 19), code: a.code,
               severity: a.severity, src: a.src, value: a.value, msg: a.msg });
rows.length = Math.min(rows.length, 50);
flow.set('alarms', rows);
const toast = a.severity === 'crit' ? { payload: a.code + ': ' + a.msg } : null;
return [{ payload: rows.slice(), action: 'replace' }, toast];
""",
}


# --------------------------------------------------------------------------- builders
class Flow:
    """Collects nodes with simple grid positions."""

    def __init__(self) -> None:
        self.nodes: list[dict] = []
        self.cfg: list[dict] = []

    def add(
        self, key: str, typ: str, col: int, row: int, wires: list[list[str]] | None = None, **props
    ) -> str:
        node = {"id": nid(key), "type": typ, "z": TAB, **props, "x": 160 + col * 240, "y": 40 + row * 40}
        node["wires"] = wires if wires is not None else []
        self.nodes.append(node)
        return node["id"]

    def config(self, node: dict) -> str:
        self.cfg.append(node)
        return node["id"]


def page(key: str, name: str, path: str, icon: str, order: int) -> dict:
    return {
        "id": nid(f"page:{key}"),
        "type": "ui-page",
        "name": name,
        "ui": BASE,
        "path": path,
        "icon": icon,
        "layout": "grid",
        "theme": THEME,
        "breakpoints": [
            {"name": "Default", "px": 0, "cols": 3},
            {"name": "Tablet", "px": 576, "cols": 6},
            {"name": "Small Desktop", "px": 768, "cols": 9},
            {"name": "Desktop", "px": 1024, "cols": 12},
        ],
        "order": order,
        "className": "",
        "visible": "true",
        "disabled": "false",
    }


def group(key: str, name: str, page_key: str, width: int, order: int) -> dict:
    return {
        "id": nid(f"group:{key}"),
        "type": "ui-group",
        "name": name,
        "page": nid(f"page:{page_key}"),
        "width": width,
        "height": 1,
        "order": order,
        "showTitle": True,
        "className": "",
        "visible": "true",
        "disabled": "false",
        "groupType": "default",
    }


def G(key: str) -> str:  # noqa: N802 - short alias for a group id
    return nid(f"group:{key}")


def gauge(f: Flow, key, grp, order, title, units, gmin, gmax, segs, col, row):
    return f.add(
        key,
        "ui-gauge",
        col,
        row,
        [[]],
        name=title,
        group=G(grp),
        order=order,
        width=3,
        height=3,
        gtype="gauge-half",
        gstyle="needle",
        title=title,
        alwaysShowTitle=False,
        floatingTitlePosition="top-left",
        units=units,
        icon="",
        prefix="",
        suffix="",
        segments=[{"from": s, "color": c} for s, c in segs],
        min=gmin,
        max=gmax,
        sizeThickness=16,
        sizeGap=4,
        sizeKeyThickness=8,
        styleRounded=True,
        styleGlow=False,
        className="",
        value="payload",
        valueType="msg",
    )


def chart(f: Flow, key, grp, order, label, col, row, width=6, height=4, ylabel="", traj=False, older_min=30):
    props = dict(
        name=label,
        group=G(grp),
        label=label,
        order=order,
        chartType="line",
        xAxisLabel="",
        xAxisType="time",
        xAxisFormat="",
        xAxisFormatType="auto",
        xmin="",
        xmax="",
        yAxisLabel=ylabel,
        ymin="",
        ymax="",
        bins=10,
        stackSeries=False,
        pointShape="false",
        pointRadius=2,
        showLegend=True,
        removeOlderPoints="",
        interpolation="linear",
        width=width,
        height=height,
        className="",
        textColor=["#666666"],
        textColorDefault=True,
        gridColor=["#e5e5e5"],
        gridColorDefault=True,
        colors=[
            "#0095FF",
            "#FF7F0E",
            "#2CA02C",
            "#A347E1",
            "#D62728",
            "#FF9896",
            "#9467BD",
            "#C5B0D5",
            "#FF0000",
        ],
    )
    if traj:  # array of {x, y, series}, replaced each time; x = message time (ms)
        props.update(
            category="series",
            categoryType="property",
            xAxisProperty="x",
            xAxisPropertyType="property",
            yAxisProperty="y",
            yAxisPropertyType="property",
            action="replace",
            removeOlder="0",
            removeOlderUnit="60",
        )
    else:  # one value per message, series = msg.topic, x = arrival time
        props.update(
            category="topic",
            categoryType="msg",
            xAxisProperty="",
            xAxisPropertyType="timestamp",
            yAxisProperty="payload",
            yAxisPropertyType="msg",
            action="append",
            removeOlder=str(older_min),
            removeOlderUnit="60",
        )
    return f.add(key, "ui-chart", col, row, [[]], **props)


def text(f: Flow, key, grp, order, label, col, row, width=0):
    return f.add(
        key,
        "ui-text",
        col,
        row,
        None,
        name=label,
        group=G(grp),
        order=order,
        width=width,
        height=0,
        label=label,
        format="{{msg.payload}}",
        layout="row-spread",
        style=False,
        font="",
        fontSize=16,
        color="#717171",
        wrapText=False,
        className="",
        value="payload",
        valueType="msg",
    )


def switch(f: Flow, key, grp, order, label, topic, wires, col, row):
    return f.add(
        key,
        "ui-switch",
        col,
        row,
        wires,
        name=label,
        label=label,
        group=G(grp),
        order=order,
        width=0,
        height=0,
        passthru=False,
        decouple=False,
        topic=topic,
        topicType="str",
        style="",
        className="",
        layout="row-spread",
        clickableArea="switch",
        onvalue="1",
        onvalueType="num",
        onicon="",
        oncolor="",
        offvalue="0",
        offvalueType="num",
        officon="",
        offcolor="",
    )


def slider(f: Flow, key, grp, order, label, topic, wires, col, row):
    return f.add(
        key,
        "ui-slider",
        col,
        row,
        wires,
        name=label,
        label=label,
        group=G(grp),
        order=order,
        width=0,
        height=0,
        passthru=False,
        outs="end",
        topic=topic,
        topicType="str",
        thumbLabel=True,
        showTicks="false",
        min=0,
        max=100,
        step=5,
        className="",
        iconPrepend="",
        iconAppend="",
        color="",
        colorTrack="",
        colorThumb="",
        showTextField=True,
        tooltip="",
    )


def dropdown(f: Flow, key, grp, order, label, topic, options, wires, col, row):
    return f.add(
        key,
        "ui-dropdown",
        col,
        row,
        wires,
        name=label,
        label=label,
        group=G(grp),
        order=order,
        width=0,
        height=0,
        passthru=False,
        multiple=False,
        chips=False,
        clearable=False,
        options=[{"label": lab, "value": val, "type": "str"} for lab, val in options],
        payload="",
        topic=topic,
        topicType="str",
        className="",
        typeIsComboBox=False,
        msgTrigger="onChange",
        tooltip="",
    )


def fn(f: Flow, key, name, code_key, outputs, wires, col, row):
    return f.add(
        key,
        "function",
        col,
        row,
        wires,
        name=name,
        func=JS[code_key].strip() + "\n",
        outputs=outputs,
        timeout=0,
        noerr=0,
        initialize="",
        finalize="",
        libs=[],
    )


def mqtt_in(f: Flow, key, name, topic_var, wires, row, qos="0"):
    return f.add(
        key,
        "mqtt in",
        0,
        row,
        wires,
        name=name,
        topic="${" + topic_var + "}",
        qos=qos,
        datatype="json",
        broker=BROKER,
        nl=False,
        rap=True,
        rh=0,
        inputs=0,
    )


def mqtt_out(f: Flow, key, name, topic_var, row):
    return f.add(
        key,
        "mqtt out",
        3,
        row,
        [],
        name=name,
        topic="${" + topic_var + "}",
        qos="1",
        retain="false",
        respTopic="",
        contentType="",
        userProps="",
        correl="",
        expiry="",
        broker=BROKER,
    )


def build(host: str | None = None) -> list[dict]:
    """Return the complete flow list."""
    f = Flow()
    tab = {
        "id": TAB,
        "type": "tab",
        "label": "Greenhouse",
        "disabled": False,
        "info": "Generated by nodered/build_flows.py; do not edit in the UI.",
        "env": [
            {"name": k, "value": f'"course/" & $env("TEAM_ID") & "/greenhouse/{v}"', "type": "jsonata"}
            for k, v in TOPICS.items()
        ],
    }
    f.config(
        {
            "id": BROKER,
            "type": "mqtt-broker",
            "name": "local broker",
            "broker": host or "${MQTT_HOST}",
            "port": "1883" if host else "${MQTT_PORT}",
            "clientid": "",
            "autoConnect": True,
            "usetls": False,
            "protocolVersion": "4",
            "keepalive": "60",
            "cleansession": True,
            "autoUnsubscribe": True,
            "birthTopic": "",
            "birthQos": "0",
            "birthRetain": "false",
            "birthPayload": "",
            "birthMsg": {},
            "closeTopic": "",
            "closeQos": "0",
            "closeRetain": "false",
            "closePayload": "",
            "closeMsg": {},
            "willTopic": "",
            "willQos": "0",
            "willRetain": "false",
            "willPayload": "",
            "willMsg": {},
            "userProps": "",
            "sessionExpiry": "",
        }
    )
    f.config(
        {
            "id": BASE,
            "type": "ui-base",
            "name": "Greenhouse",
            "path": "/dashboard",
            "appIcon": "",
            "includeClientData": True,
            "acceptsClientConfig": ["ui-notification", "ui-control"],
            "showPathInSidebar": False,
            "headerContent": "page",
            "navigationStyle": "default",
            "titleBarStyle": "default",
            "showReconnectNotification": True,
            "notificationDisplayTime": 1,
            "showDisconnectNotification": True,
            "allowInstall": False,
        }
    )
    f.config(
        {
            "id": THEME,
            "type": "ui-theme",
            "name": "Greenhouse theme",
            "colors": {
                "surface": "#1e5631",
                "primary": "#2e7d32",
                "bgPage": "#f4f7f4",
                "groupBg": "#ffffff",
                "groupOutline": "#cfd8cf",
            },
            "sizes": {
                "density": "default",
                "pagePadding": "12px",
                "groupGap": "12px",
                "groupBorderRadius": "6px",
                "widgetGap": "12px",
            },
        }
    )
    for i, (k, name, path, icon) in enumerate(
        [
            ("live", "Live", "/live", "sprout"),
            ("control", "Control", "/control", "tune"),
            ("twin", "Twin", "/twin", "chart-bell-curve-cumulative"),
            ("whatif", "What-if", "/what-if", "flask-outline"),
            ("alarms", "Alarms", "/alarms", "alert"),
        ]
    ):
        f.config(page(k, name, path, icon, i + 1))
    for key, name, pg, width, order in [
        ("now", "Now", "live", 12, 1),
        ("trends", "Last 30 min", "live", 12, 2),
        ("devices", "Devices", "live", 12, 3),
        ("mode", "Mode", "control", 4, 1),
        ("act", "Actuators", "control", 4, 2),
        ("ack", "Last command", "control", 4, 3),
        ("twinchart", "Measured vs twin", "twin", 8, 1),
        ("twinnum", "Twin numbers", "twin", 4, 2),
        ("traj", "30-min forecast", "twin", 12, 3),
        ("wiin", "Scenario", "whatif", 4, 1),
        ("wiout", "Result", "whatif", 8, 2),
        ("alarms", "Alarms (last 50)", "alarms", 12, 1),
    ]:
        f.config(group(key, name, pg, width, order))

    # ---------------- Live page
    gz = [
        (
            "g_temp",
            "Temperature",
            "°C",
            0,
            50,
            [(0, "#2196f3"), (17, "#4caf50"), (30, "#ff9800"), (35, "#f44336")],
        ),
        ("g_hum", "Humidity", "%", 0, 100, [(0, "#ff9800"), (40, "#4caf50"), (85, "#2196f3")]),
        ("g_soil", "Soil", "%", 0, 100, [(0, "#f44336"), (35, "#ff9800"), (45, "#4caf50")]),
        ("g_lux", "Light", "lux", 0, 60000, [(0, "#607d8b"), (5000, "#ffc107"), (30000, "#ff9800")]),
    ]
    gids = [gauge(f, k, "now", i + 1, t, u, lo, hi, s, 2, i) for i, (k, t, u, lo, hi, s) in enumerate(gz)]
    cids = [
        chart(f, f"c_{n}", "trends", i + 1, title, 2, 4 + i, width=6, height=4, ylabel=unit)
        for i, (n, title, unit) in enumerate(
            [
                ("temp", "Temperature", "°C"),
                ("hum", "Humidity", "%"),
                ("soil", "Soil moisture", "%"),
                ("lux", "Light", "lux"),
            ]
        )
    ]
    t_out = text(f, "t_out", "devices", 1, "Outdoor T", 2, 8)
    live_fn = fn(
        f,
        "f_tel",
        "split telemetry",
        "telemetry",
        9,
        [[g] for g in gids] + [[c] for c in cids] + [[t_out]],
        1,
        3,
    )
    mqtt_in(f, "in_tel", "telemetry", "T_TELEMETRY", [[live_fn]], 3)
    act_txt = [
        text(f, f"t_{k}", "devices", i + 2, label, 2, 9 + i)
        for i, (k, label) in enumerate(
            [("fan", "Fan"), ("heater", "Heater"), ("pump", "Pump"), ("grow", "Grow light"), ("mode", "Mode")]
        )
    ]
    edge_txt = text(f, "t_edge", "devices", 7, "Edge", 2, 14)
    twin_txt = text(f, "t_twinst", "devices", 8, "Twin", 2, 15)
    st_live = fn(f, "f_state_live", "state -> live", "state_live", 5, [[t] for t in act_txt], 1, 10)
    f_st = fn(f, "f_status", "status text", "status", 1, [[edge_txt]], 1, 14)
    f_tst = fn(f, "f_twinstatus", "twin status text", "status", 1, [[twin_txt]], 1, 15)
    mqtt_in(f, "in_status", "status", "T_STATUS", [[f_st]], 14, qos="1")
    mqtt_in(f, "in_twinstatus", "twin/status", "T_TWIN_STATUS", [[f_tst]], 15, qos="1")

    # ---------------- Control page
    out_cmd = mqtt_out(f, "out_cmd", "cmd", "T_CMD", 18)
    f_mode = fn(f, "f_mode", "mode -> cmd", "mode_cmd", 1, [[out_cmd]], 2, 17)
    f_set = fn(f, "f_set", "set -> cmd", "set_cmd", 1, [[out_cmd]], 2, 19)
    dd = dropdown(
        f,
        "dd_mode",
        "mode",
        1,
        "Mode",
        "mode",
        [("manual", "manual"), ("rule", "rule"), ("twin", "twin")],
        [[f_mode]],
        1,
        17,
    )
    sws = [
        switch(f, f"sw_{k}", "act", i + 1, label, k, [[f_set]], 1, 18 + i)
        for i, (k, label) in enumerate([("fan", "Fan"), ("heater", "Heater"), ("pump", "Pump")])
    ]
    sl = slider(f, "sl_grow", "act", 4, "Grow light %", "grow", [[f_set]], 1, 21)
    ack = text(f, "t_ack", "ack", 1, "Ack", 1, 22)
    st_ctl = fn(
        f,
        "f_state_ctl",
        "state -> controls",
        "state_controls",
        6,
        [[dd], *[[s] for s in sws], [sl], [ack]],
        0,
        20,
    )
    mqtt_in(f, "in_state", "state", "T_STATE", [[st_live, st_ctl]], 11, qos="1")
    # state_ctl has an extra column; keep it to the right of mqtt-in visually
    for n in f.nodes:
        if n["id"] == st_ctl:
            n["x"] = 400

    # ---------------- Twin page
    c_mvp = chart(
        f,
        "c_mvp",
        "twinchart",
        1,
        "Temperature: measured vs twin",
        2,
        24,
        width=8,
        height=5,
        ylabel="°C",
        older_min=60,
    )
    c_traj = chart(
        f,
        "c_traj",
        "traj",
        1,
        "Forecast trajectory (next 30 min)",
        2,
        25,
        width=12,
        height=4,
        ylabel="°C",
        traj=True,
    )
    nums = [
        text(f, f"t_{k}", "twinnum", i + 1, label, 2, 26 + i)
        for i, (k, label) in enumerate(
            [
                ("t30", "T +30 min"),
                ("t30off", "T +30 min (do nothing)"),
                ("rmse1", "RMSE 1-step"),
                ("rmse30", "RMSE 30-min"),
                ("reason", "Last decision"),
            ]
        )
    ]
    f_pred = fn(
        f, "f_pred", "predict -> twin page", "predict", 7, [[c_mvp], [c_traj], *[[t] for t in nums]], 1, 26
    )
    mqtt_in(f, "in_pred", "twin/predict", "T_PREDICT", [[f_pred]], 26)

    # ---------------- What-if page
    out_wi = mqtt_out(f, "out_wi", "whatif/req", "T_WHATIF_REQ", 33)
    f_wi = fn(f, "f_wi", "what-if request", "whatif_req", 1, [[out_wi]], 2, 33)
    switch(f, "wi_fan", "wiin", 1, "Fan", "fan", [[f_wi]], 1, 32)
    switch(f, "wi_heater", "wiin", 2, "Heater", "heater", [[f_wi]], 1, 33)
    slider(f, "wi_grow", "wiin", 3, "Grow light %", "grow", [[f_wi]], 1, 34)
    dropdown(
        f,
        "wi_h",
        "wiin",
        4,
        "Horizon (default 30 min)",
        "h_s",
        [("15 min", "900"), ("30 min", "1800"), ("60 min", "3600")],
        [[f_wi]],
        1,
        35,
    )
    f.add(
        "wi_run",
        "ui-button",
        1,
        36,
        [[f_wi]],
        name="Run what-if",
        group=G("wiin"),
        label="Run what-if",
        order=5,
        width=0,
        height=0,
        emulateClick=False,
        tooltip="",
        color="",
        bgcolor="",
        className="",
        icon="play",
        iconPosition="left",
        payload="run",
        payloadType="str",
        topic="run",
        topicType="str",
        buttonColor="",
        textColor="",
        iconColor="",
        enableClick=True,
        enablePointerdown=False,
        pointerdownPayload="",
        pointerdownPayloadType="str",
        enablePointerup=False,
        pointerupPayload="",
        pointerupPayloadType="str",
    )
    c_wi = chart(
        f, "c_wi", "wiout", 1, "Scenario vs baseline", 3, 38, width=8, height=5, ylabel="°C", traj=True
    )
    t_wi = text(f, "t_wi", "wiout", 2, "Result", 3, 39)
    f_wires = fn(f, "f_wires", "what-if result", "whatif_res", 2, [[c_wi], [t_wi]], 1, 38)
    mqtt_in(f, "in_wires", "whatif/res", "T_WHATIF_RES", [[f_wires]], 38, qos="1")

    # ---------------- Alarms page
    table = f.add(
        "tbl_alarms",
        "ui-table",
        2,
        41,
        [[]],
        name="alarms",
        group=G("alarms"),
        label="",
        order=1,
        width=12,
        height=0,
        maxrows=0,
        passthru=False,
        autocols=True,
        showSearch=True,
        deselect=True,
        selectionType="none",
        columns=[],
        mobileBreakpoint="sm",
        mobileBreakpointType="defaults",
        action="replace",
        className="",
    )
    toast = f.add(
        "toast",
        "ui-notification",
        2,
        42,
        [[]],
        name="crit toast",
        ui=BASE,
        position="top right",
        colorDefault=False,
        color="#d32f2f",
        displayTime="5",
        showCountdown=True,
        outputs=1,
        allowDismiss=True,
        dismissText="Close",
        allowConfirm=False,
        confirmText="Confirm",
        showInput=False,
        inputType="text",
        inputLabel="",
        raw=False,
        className="",
    )
    f_al = fn(f, "f_alarm", "alarm -> table/toast", "alarm", 2, [[table], [toast]], 1, 41)
    mqtt_in(f, "in_alarm", "alarm", "T_ALARM", [[f_al]], 41, qos="1")

    return [tab, *f.cfg, *f.nodes]


def main(argv: list[str] | None = None) -> None:
    """CLI: write flows.json."""
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--host", default=None, help="fixed MQTT host (default: ${MQTT_HOST} from the container)")
    p.add_argument("--out", default=str(OUT))
    args = p.parse_args(argv)
    flows = build(args.host)
    Path(args.out).write_text(json.dumps(flows, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {args.out}: {len(flows)} nodes")


if __name__ == "__main__":
    main()
