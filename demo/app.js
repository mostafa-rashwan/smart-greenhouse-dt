// The demo page: asks the worker to move the simulation forward and draws what comes back.
import { drawChart } from "./chart.js";

const WARM_UP_S = 3 * 3600; // simulate three hours first, so the chart is not empty
const TICK_MS = 500;
const WINDOW_MS = 6 * 3600 * 1000;
const $ = (id) => document.getElementById(id);
const clock = (ts) => new Date(ts).toISOString().slice(11, 16);
const num = (v, digits, unit) => (v === null || v === undefined ? "no reading" : v.toFixed(digits) + " " + unit);

let worker, points = [], view = null, playing = true, busy = false, nextId = 0;
const waiting = new Map();

function ask(method, args) {
  const id = nextId++;
  worker.postMessage({ id, method, args });
  return new Promise((resolve, reject) => waiting.set(id, { resolve, reject }));
}

function status(kind, title, detail) {
  $("status").className = "status " + kind;
  if ($("status-title").textContent !== title) $("status-title").textContent = title;
  $("status-detail").textContent = detail;
}

function fail(text) {
  playing = false;
  $("app").inert = true;
  $("retry").hidden = false;
  status("error", "The demo stopped", "Check your connection and try again. Details: " + text);
}

// ---------------------------------------------------------------- simulation
function boot() {
  $("retry").hidden = true;
  worker = new Worker(new URL("worker.js", import.meta.url), { type: "module" });
  worker.onerror = (e) => fail(e.message || "the Python worker could not be loaded");
  worker.onmessage = ({ data }) => {
    if (data.type === "progress") return status("loading", data.text, "The first visit takes the longest.");
    const w = waiting.get(data.id);
    waiting.delete(data.id);
    if (data.type === "error") w.reject(new Error(data.text));
    else w.resolve(data.value);
  };
  newDay();
}

async function newDay() {
  const mode = view ? view.mode : "twin";
  busy = true;
  points = [];
  $("events").replaceChildren();
  try {
    const first = ask("new", { mode, seconds: WARM_UP_S });
    if (view) status("loading", "Preparing the first three hours", "This takes a few seconds.");
    show(await first);
    $("app").inert = false;
    setPlaying(true);
  } catch (err) {
    fail(err.message);
  }
  busy = false;
}

async function run(method, args) { // one request at a time, so a slow device never builds up a queue
  if (busy) return false;
  busy = true;
  try {
    show(await ask(method, args));
  } catch (err) {
    fail(err.message);
  }
  busy = false;
  return true;
}

async function send(change) { // a click must not be lost because a time step is running
  while (busy) await new Promise((r) => setTimeout(r, 20));
  await run("command", { change });
}

setInterval(() => {
  if (playing && view && !document.hidden) run("advance", { seconds: (Number($("speed").value) * TICK_MS) / 1000 });
}, TICK_MS);

function setPlaying(value) {
  playing = value;
  $("play").textContent = playing ? "Pause" : "Continue";
  showStatus();
}

// ---------------------------------------------------------------- display
function showStatus() {
  const day = new Date(view.ts).toLocaleDateString("en-GB", { day: "numeric", month: "long", timeZone: "UTC" });
  status("live", playing ? "Running" : "Paused",
    `Greenhouse time ${clock(view.ts)}, ${day}. Last reading ${clock(view.telemetry.ts)}. All data is simulated.`);
}

function show(v) {
  view = v;
  points = points.concat(v.points).filter((p) => p.ts > v.ts - WINDOW_MS);
  const t = v.telemetry, p = v.predict;
  $("r-temp").textContent = num(t.temp, 1, "°C");
  $("r-next").textContent = num(p.t_pred_h, 1, "°C");
  $("r-out").textContent = num(t.t_out, 1, "°C");
  $("r-hum").textContent = num(t.hum, 0, "%");
  $("r-soil").textContent = num(t.soil, 0, "%");
  $("r-lux").textContent = num(t.lux / 1000, 1, "klx");
  $("score").textContent = p.rmse_h === null
    ? "The forecast is scored once its 30 minutes have passed."
    : `Typical forecast error over the last ${Math.round((p.n_h * 5) / 60)} minutes: ${p.rmse_h.toFixed(2)} °C (RMSE).`;
  for (const el of document.querySelectorAll("[name=mode]")) el.checked = el.value === v.mode;
  for (const el of document.querySelectorAll("[data-device]")) el.checked = v.act[el.dataset.device] > 0;
  for (const e of v.events) {
    const li = document.createElement("li"), time = document.createElement("time");
    time.textContent = clock(e.ts);
    li.append(time, e.text);
    $("events").prepend(li);
  }
  while ($("events").children.length > 40) $("events").lastChild.remove();
  $("table").replaceChildren(...points.slice(-60).filter((_, i) => i % 5 === 4).reverse().map((q) => {
    const tr = document.createElement("tr");
    for (const text of [clock(q.ts + 30000), // to the nearest minute
      num(q.measured, 1, ""), q.earlier === null ? "none yet" : q.earlier.toFixed(1)]) {
      tr.insertCell().textContent = text;
    }
    return tr;
  }));
  showStatus();
  drawMain();
}

function drawMain() {
  const line = (key) => points.map((q) => [q.ts, q[key]]);
  drawChart($("chart"), {
    label: "Measured and forecast temperature over the last hours",
    height: 320, now: view.ts, band: [18, 30], y: [16, 32],
    series: [
      { cls: "earlier", name: "Forecast 30 min earlier", data: line("earlier") },
      { cls: "measured", name: "Measured", data: line("measured") },
      { cls: "next", name: "Forecast", data: view.predict.traj },
    ],
  });
}

let answer = null;
function drawAnswer() {
  if (!answer) return;
  drawChart($("whatif-chart"), {
    label: "Forecast with your choice and with the devices as they are", height: 200,
    series: [
      { cls: "baseline", name: "As they are", data: answer.baseline_traj },
      { cls: "scenario", name: "Your choice", data: answer.traj },
    ],
  });
}

// ---------------------------------------------------------------- controls
$("play").onclick = () => setPlaying(!playing);
$("restart").onclick = async () => {
  while (busy) await new Promise((r) => setTimeout(r, 20));
  newDay();
};
$("retry").onclick = () => location.reload();
$("modes").onchange = (e) => send({ mode: e.target.value });
$("devices").onchange = (e) => {
  const { device } = e.target.dataset;
  send({ set: { [device]: e.target.checked ? (device === "grow" ? 80 : 1) : 0 } });
};
$("whatif").onsubmit = async (e) => {
  e.preventDefault();
  const f = e.target;
  const act = { fan: +f.fan.checked, heater: +f.heater.checked, grow: f.grow.checked ? 80 : 0 };
  $("whatif-text").textContent = "Asking the twin…";
  try {
    answer = await ask("whatif", { act, h_s: Number(f.h_s.value) });
  } catch (err) {
    $("whatif-text").textContent = "The twin could not answer: " + err.message;
    return;
  }
  const diff = answer.t_end - answer.baseline_t_end;
  const change = Math.abs(diff) < 0.05 ? "about the same as" : `${Math.abs(diff).toFixed(1)} °C ${diff > 0 ? "warmer" : "cooler"} than`;
  $("whatif-text").textContent = `Asked at ${clock(answer.ts)}: after ${answer.h_s / 60} minutes it would be `
    + `${answer.t_end.toFixed(1)} °C, ${change} leaving the devices as they are.`;
  $("whatif-legend").hidden = false;
  drawAnswer();
};
new ResizeObserver(() => { if (view) drawMain(); drawAnswer(); }).observe($("app"));

boot();
