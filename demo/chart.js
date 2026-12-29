// A small SVG line chart of temperature over time, with a crosshair that shows the values under the pointer.
const NS = "http://www.w3.org/2000/svg";
const PAD = { left: 44, right: 12, top: 10, bottom: 24 };
const clock = (ts) => new Date(ts).toISOString().slice(11, 16);
const TIME_STEPS_MIN = [5, 10, 15, 30, 60, 120];

function add(parent, tag, attrs, text) {
  const el = document.createElementNS(NS, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  if (text !== undefined) el.textContent = text;
  parent.append(el);
  return el;
}

/** Draw into `box`. opts: {label, height, series: [{cls, name, data: [[ts, value]]}], y?, band?, now?} */
export function drawChart(box, { label, height, series, y, band, now }) {
  const width = box.clientWidth;
  if (!width) return;
  const all = series.flatMap((s) => s.data).filter(([, v]) => v !== null);
  const times = all.map(([t]) => t), values = all.map(([, v]) => v);
  const x0 = Math.min(...times), x1 = Math.max(...times);
  const lo = Math.floor(Math.min(...values, ...(y ? [y[0]] : [])) - (y ? 0 : 0.3));
  const hi = Math.ceil(Math.max(...values, ...(y ? [y[1]] : [])) + (y ? 0 : 0.3));
  const X = (t) => PAD.left + ((t - x0) / (x1 - x0)) * (width - PAD.left - PAD.right);
  const Y = (v) => height - PAD.bottom - ((v - lo) / (hi - lo)) * (height - PAD.top - PAD.bottom);

  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", `0 0 ${width} ${height}`);
  svg.setAttribute("height", height);
  svg.setAttribute("role", "img");
  svg.setAttribute("aria-label", label);
  if (band) {
    add(svg, "rect", { class: "band", x: PAD.left, width: width - PAD.left - PAD.right, y: Y(band[1]), height: Y(band[0]) - Y(band[1]) });
  }
  const yStep = [1, 2, 5, 10].find((s) => (hi - lo) / s <= 8) || 20;
  for (let v = Math.ceil(lo / yStep) * yStep; v <= hi; v += yStep) {
    add(svg, "line", { class: "grid", x1: PAD.left, x2: width - PAD.right, y1: Y(v), y2: Y(v) });
    add(svg, "text", { x: PAD.left - 6, y: Y(v) + 4, "text-anchor": "end" }, v + " °C");
  }
  const xStep = (TIME_STEPS_MIN.find((m) => (x1 - x0) / 60000 / m <= width / 75) || 240) * 60000;
  for (let t = Math.ceil(x0 / xStep) * xStep; t <= x1; t += xStep) {
    if (X(t) < PAD.left + 14 || X(t) > width - 26) continue;
    add(svg, "text", { x: X(t), y: height - 6, "text-anchor": "middle" }, clock(t));
  }
  if (now) {
    add(svg, "line", { class: "now", x1: X(now), x2: X(now), y1: PAD.top, y2: height - PAD.bottom });
    add(svg, "text", { x: X(now) - 5, y: PAD.top + 10, "text-anchor": "end" }, "now");
  }
  for (const s of series) {
    let d = "", pen = "M";
    for (const [t, v] of s.data) {
      if (v === null) { pen = "M"; continue; } // a missing reading leaves a gap
      d += `${pen}${X(t).toFixed(1)} ${Y(v).toFixed(1)}`;
      pen = "L";
    }
    add(svg, "path", { class: s.cls, d });
  }

  const cross = add(svg, "line", { class: "cross", y1: PAD.top, y2: height - PAD.bottom, visibility: "hidden" });
  const tip = document.createElement("div");
  tip.className = "tip";
  tip.hidden = true;
  const point = (clientX) => {
    const px = clientX - box.getBoundingClientRect().left;
    const t = x0 + ((px - PAD.left) / (width - PAD.left - PAD.right)) * (x1 - x0);
    if (t < x0 || t > x1) return leave();
    const lines = series.flatMap((s) => {
      const near = s.data.filter(([, v]) => v !== null)
        .reduce((a, b) => (!a || Math.abs(b[0] - t) < Math.abs(a[0] - t) ? b : a), null);
      return near && Math.abs(near[0] - t) <= 90000 ? [`${s.name}: ${near[1].toFixed(1)} °C`] : [];
    });
    if (!lines.length) return leave();
    const title = document.createElement("b");
    title.textContent = clock(t);
    tip.replaceChildren(title, ...lines.map((text) => Object.assign(document.createElement("span"), { textContent: text })));
    tip.hidden = false;
    tip.style.left = Math.max(0, px > width / 2 ? px - tip.offsetWidth - 10 : px + 10) + "px";
    cross.setAttribute("x1", px);
    cross.setAttribute("x2", px);
    cross.setAttribute("visibility", "visible");
  };
  const leave = () => {
    tip.hidden = true;
    cross.setAttribute("visibility", "hidden");
    box.pointerX = null;
  };
  box.onpointermove = (e) => { box.pointerX = e.clientX; point(e.clientX); };
  box.onpointerdown = box.onpointermove;
  box.onpointerleave = leave;
  box.replaceChildren(svg, tip);
  if (box.pointerX) point(box.pointerX); // keep the tooltip while the chart moves on
}
