// Minimal SVG charts: line (crosshair), bars (+CI whiskers, reference line),
// scatter (nearest-point hover), histogram. One tooltip element for the page.
import { h, s, clear } from "./util.js";
import { reveal } from "./motion.js";

let tip, keyboard = false;
document.addEventListener("pointermove", () => { keyboard = false; }, true);
document.addEventListener("keydown", () => document.querySelector(".chart.pointed")?.classList.remove("pointed"), true);
function tooltip() {
  if (!tip) {
    tip = h("div", { class: "tooltip", role: "status" });
    document.body.append(tip);
  }
  return tip;
}
export function showTip(evt, rows) {
  const t = clear(tooltip());
  for (const r of rows) {
    t.append(h("div", { class: "tip-row" },
      r.color ? h("span", { class: "tip-key", style: `background:${r.color}` }) : null,
      h("strong", { text: r.value }), r.label ? h("span", { class: "tip-label", text: r.label }) : null));
  }
  // The top layer, so it shows over an open sheet too.
  if (t.showPopover) { t.popover = "manual"; if (!t.matches(":popover-open")) t.showPopover(); }
  t.style.opacity = "1";
  shownAt = performance.now();
  const pad = 14, w = t.offsetWidth, hgt = t.offsetHeight;
  let x = evt.clientX + pad, y = evt.clientY + pad;
  if (x + w > window.innerWidth - 8) x = evt.clientX - w - pad;
  if (y + hgt > window.innerHeight - 8) y = evt.clientY - hgt - pad;
  t.style.transform = `translate(${Math.max(8, x)}px, ${Math.max(8, y)}px)`;
}
export function hideTip() {
  if (tip) tip.style.opacity = "0";
}

// A tap keeps the reading visible until the next gesture.
document.addEventListener("pointerdown", event => {
  keyboard = false;
  hideTip();
  // Focus lets arrow keys carry on from here; the ring waits for a key.
  const chart = event.target.closest(".chart");
  chart?.classList.add("pointed");
  chart?.focus({ preventScroll: true });
}, true);
window.addEventListener("wheel", hideTip, { passive: true });
window.addEventListener("touchmove", hideTip, { passive: true });
window.addEventListener("hashchange", hideTip);
let shownAt = 0; // a scroll that the reading itself caused doesn't dismiss it
window.addEventListener("scroll", () => { if (performance.now() - shownAt > 250) hideTip(); }, { passive: true, capture: true });

export function inspect(f, count, select, activate) {
  let index = 0;
  const title = f.svg.closest(".card")?.querySelector("h3")?.textContent || "Chart";
  f.svg.setAttribute("aria-label", title + ". Use left and right arrows to inspect values." + (activate ? " Press Enter to open." : ""));
  const read = () => {
    keyboard = true;
    const r = f.svg.getBoundingClientRect();
    select(index, { clientX: r.left + r.width / 2, clientY: Math.max(10, r.top + 25) });
  };
  f.svg.addEventListener("focus", () => { if (f.svg.matches(":focus-visible:not(.pointed)")) read(); });
  f.svg.addEventListener("blur", hideTip);
  f.svg.addEventListener("keydown", e => {
    if (e.key === "Escape") return hideTip();
    if (e.key === "Enter" && activate) return activate(index);
    if (!["ArrowRight", "ArrowLeft", "Home", "End"].includes(e.key)) return;
    e.preventDefault();
    index = e.key === "Home" ? 0 : e.key === "End" ? count - 1 :
      Math.max(0, Math.min(count - 1, index + (e.key === "ArrowRight" ? 1 : -1)));
    read();
  });
}

// Colors stay CSS variables, so a chart follows the theme without a redraw.
const css = (name) => `var(${name})`;

export function niceTicks(lo, hi, count = 5) {
  if (lo === hi) { lo -= 1; hi += 1; }
  const span = hi - lo;
  const step0 = span / count;
  const mag = 10 ** Math.floor(Math.log10(step0));
  const step = [1, 2, 2.5, 5, 10].map((m) => m * mag).find((st) => span / st <= count) || 10 * mag;
  const ticks = [];
  const end = Math.ceil(hi / step - 1e-9) * step; // always cover the max
  for (let v = Math.floor(lo / step) * step; v <= end + 1e-9; v += step) ticks.push(+v.toFixed(10));
  return ticks;
}

// A few half- or whole-point steps with room above and below, never a scale so tight that half a point looks huge.
function lineTicks(ys) {
  const lo = Math.min(...ys), hi = Math.max(...ys), step = [1, 2, 5, 10].find((v) => (hi - lo) / v <= 4) || 20, ticks = [];
  for (let v = Math.floor(lo / step - 0.5) * step; ; v += step) { ticks.push(v); if (v >= hi + step / 2) return ticks; }
}

function frame(el, { height = 260, left = 48, right = 16, top = 14, bottom = 32, fixed = false } = {}) {
  clear(el);
  const width = el.clientWidth || 600;
  if (!fixed) height = Math.max(height, Math.min(460, Math.max(320, Math.round(window.innerHeight * .46))));
  left += 14;
  right += 8;
  bottom += 10;
  const svg = s("svg", { viewBox: `0 0 ${width} ${height}`, width: "100%", height, class: "chart", role: "group", tabindex: 0 });
  el.append(svg, h("small", { class: "inspect", text: "← → to inspect" }));
  reveal(svg);
  return { svg, width, height, x0: left, x1: width - right, y0: height - bottom, y1: top };
}

function yAxis(f, ticks, y, format) {
  const g = s("g", { class: "axis" });
  for (const t of ticks) {
    g.append(s("line", { x1: f.x0, x2: f.x1, y1: y(t), y2: y(t), class: t === 0 ? "baseline" : "grid" }));
    g.append(s("text", { x: f.x0 - 8, y: y(t) + 4, "text-anchor": "end", text: format(t) }));
  }
  f.svg.append(g);
}

// ---- line chart ---------------------------------------------------------------
// series: [{name, color, points: [{x: Date|number, y, label?}]}]. `fit`: a number that holds until it changes (a
// betting line), so steps, and an axis around the data instead of from zero. marks: [{x, y, label}], ringed.
export function lineChart(el, { series, yFormat = (v) => v, tickFormat = yFormat, xFormat = (v) => v, height = 260, fit = false, marks = [] }) {
  const all = series.flatMap((se) => se.points);
  if (!all.length) return;
  const f = frame(el, { height, fixed: fit });
  const xs = all.map((p) => +p.x), ys = all.map((p) => p.y);
  const xmin = Math.min(...xs), xmax = Math.max(...xs);
  const ticks = fit ? lineTicks([...ys, ...marks.map((m) => m.y)]) : niceTicks(Math.min(0, ...ys), Math.max(0, ...ys));
  const ylo = ticks[0], yhi = ticks[ticks.length - 1];
  const x = (v) => f.x0 + ((+v - xmin) / (xmax - xmin || 1)) * (f.x1 - f.x0);
  const y = (v) => f.y0 - ((v - ylo) / (yhi - ylo || 1)) * (f.y0 - f.y1);
  yAxis(f, ticks, y, tickFormat);

  // x labels: first, middle, last
  const xl = s("g", { class: "axis" });
  const xsU = [...new Set(xs)].sort((a, b) => a - b);
  const picks = fit ? [xmin, xmax] : xsU.length > 2 ? [xsU[0], xsU[Math.floor(xsU.length / 2)], xsU[xsU.length - 1]] : xsU;
  picks.forEach((v, i) => xl.append(s("text", {
    x: x(v), y: f.y0 + 20, "text-anchor": picks.length === 1 ? "middle" : i === 0 ? "start" : i === picks.length - 1 ? "end" : "middle",
    text: xFormat(v),
  })));
  f.svg.append(xl);

  for (const se of series) {
    if (!se.points.length) continue;
    const d = se.points.map((p, i) => `${i ? (fit ? `H${x(p.x).toFixed(1)}L` : "L") : "M"}${x(p.x).toFixed(1)},${y(p.y).toFixed(1)}`).join("");
    if (series.length === 1 && !fit) f.svg.append(s("path", { class: "area", fill: se.color, d: `${d}L${x(se.points.at(-1).x).toFixed(1)},${y(0)}L${x(se.points[0].x).toFixed(1)},${y(0)}Z` }));
    f.svg.append(s("path", { class: "draw", pathLength: 1, d, fill: "none", stroke: se.color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }));
    const last = se.points[se.points.length - 1];
    f.svg.append(s("circle", { class: "pop late", cx: x(last.x), cy: y(last.y), r: 4, fill: se.color, stroke: css("--surface"), "stroke-width": 2 }));
  }

  for (const m of marks) f.svg.append(s("circle", { class: "pop late", cx: x(m.x), cy: y(m.y), r: 7, fill: css("--surface"), stroke: css("--ink"), "stroke-width": 2.5 }));

  // crosshair
  const cross = s("line", { y1: f.y1, y2: f.y0, class: "crosshair", visibility: "hidden" });
  const hit = s("rect", { x: f.x0, y: f.y1, width: f.x1 - f.x0, height: f.y0 - f.y1, fill: "transparent" });
  f.svg.append(cross, hit);
  const move = (evt) => {
    const r = f.svg.getBoundingClientRect();
    const px = ((evt.clientX - r.left) / r.width) * f.width;
    const xv = xmin + ((px - f.x0) / (f.x1 - f.x0)) * (xmax - xmin);
    const near = xsU.reduce((a, b) => (Math.abs(b - xv) < Math.abs(a - xv) ? b : a), xsU[0]);
    show(near, evt);
  };
  const show = (near, evt) => {
    cross.setAttribute("x1", x(near)); cross.setAttribute("x2", x(near));
    cross.setAttribute("visibility", "visible");
    const rows = [{ value: xFormat(near) }];
    for (const se of series) {
      const pts = se.points.filter((p) => +p.x <= near);
      if (pts.length) rows.push({ color: se.color, value: yFormat(pts[pts.length - 1].y), label: se.name });
    }
    for (const m of marks) if (Math.abs(x(m.x) - x(near)) < 14) rows.push({ value: m.label, label: xFormat(m.x) });
    showTip(evt, rows);
  };
  inspect(f, xsU.length, (i, evt) => show(xsU[i], evt));
  hit.addEventListener("pointerdown", move);
  hit.addEventListener("pointermove", move);
  hit.addEventListener("pointerleave", e => { if (keyboard || e.pointerType === "touch") return; cross.setAttribute("visibility", "hidden"); hideTip(); });
}

// ---- bar chart ----------------------------------------------------------------
// bars: [{label, value, lo?, hi?, n?, tipRows?}]
export function barChart(el, { bars, yFormat = (v) => v, ref, refLabel, color, height = 240, domain, signed = false }) {
  if (!bars.length) return;
  const f = frame(el, { height });
  const vals = bars.flatMap((b) => [b.value, b.lo, b.hi]).filter((v) => v != null);
  if (ref != null) vals.push(ref);
  const ticks = niceTicks(domain ? domain[0] : Math.min(0, ...vals), domain ? domain[1] : Math.max(0, ...vals));
  const ylo = ticks[0], yhi = ticks[ticks.length - 1];
  const y = (v) => f.y0 - ((v - ylo) / (yhi - ylo || 1)) * (f.y0 - f.y1);
  yAxis(f, ticks, y, yFormat);
  const band = (f.x1 - f.x0) / bars.length;
  const bw = Math.min(56, band * 0.6);
  const base = y(Math.max(ylo, Math.min(0, yhi)));
  const step = Math.max(1, Math.ceil(Math.max(...bars.map(b => String(b.label).length * 8 + 10)) / band));
  const readings = [];
  inspect(f, bars.length, (i, e) => {
    f.svg.querySelector(".selected")?.classList.remove("selected");
    readings[i].g.classList.add("selected");
    showTip(e, readings[i].rows);
  });
  bars.forEach((b, i) => {
    const cx = f.x0 + band * (i + 0.5);
    const g = s("g", { class: "bar" });
    if (b.value != null) {
      const top = y(b.value);
      const yTop = Math.min(top, base), hgt = Math.max(1, Math.abs(base - top));
      const r = Math.min(4, hgt / 2);
      // rounded data end, square at the baseline
      const up = top <= base;
      const x0 = cx - bw / 2, x1 = cx + bw / 2;
      const d = up
        ? `M${x0},${base}V${yTop + r}Q${x0},${yTop} ${x0 + r},${yTop}H${x1 - r}Q${x1},${yTop} ${x1},${yTop + r}V${base}Z`
        : `M${x0},${base}V${yTop + hgt - r}Q${x0},${yTop + hgt} ${x0 + r},${yTop + hgt}H${x1 - r}Q${x1},${yTop + hgt} ${x1},${yTop + hgt - r}V${base}Z`;
      g.append(s("path", { class: up ? "grow" : "grow down", style: `--i:${i}`, d, fill: b.color || color || css(signed ? (b.value >= 0 ? "--good" : "--bad") : "--series-1") }));
    }
    if (b.lo != null && b.hi != null) {
      g.append(s("line", { x1: cx, x2: cx, y1: y(b.lo), y2: y(b.hi), class: "whisker" }));
      g.append(s("line", { x1: cx - 6, x2: cx + 6, y1: y(b.lo), y2: y(b.lo), class: "whisker" }));
      g.append(s("line", { x1: cx - 6, x2: cx + 6, y1: y(b.hi), y2: y(b.hi), class: "whisker" }));
    }
    if (!(i % step)) g.append(s("text", { x: cx, y: f.y0 + 20, "text-anchor": "middle", class: "axis-label", text: b.label }));
    g.append(s("rect", { x: cx - band / 2, y: f.y1, width: band, height: f.y0 - f.y1, fill: "transparent" }));
    const rows = b.tipRows || [{ value: b.value == null ? "—" : yFormat(b.value), label: b.label }];
    readings.push({ g, rows });
    g.addEventListener("pointerdown", e => showTip(e, rows));
    g.addEventListener("pointermove", (e) => showTip(e, rows));
    g.addEventListener("pointerleave", e => { if (!keyboard && e.pointerType !== "touch") hideTip(); });
    f.svg.append(g);
  });
  if (ref != null) {
    f.svg.append(s("line", { x1: f.x0, x2: f.x1, y1: y(ref), y2: y(ref), class: "refline" }));
    if (refLabel) f.svg.append(s("text", { x: f.x1, y: y(ref) - 6, "text-anchor": "end", class: "ref-label", text: refLabel }));
  }
}

// ---- scatter ------------------------------------------------------------------
// points: [{x, y, tipRows, highlight?, onClick?}]
export function scatter(el, { points, xLabel, yLabel, diagonal = false, format = (v) => v, height = 320, color }) {
  if (!points.length) return;
  const f = frame(el, { height, bottom: 44, left: 52 });
  const xs = points.map((p) => p.x), ys = points.map((p) => p.y);
  let lo = Math.min(...xs, ...(diagonal ? ys : [])), hi = Math.max(...xs, ...(diagonal ? ys : []));
  const xt = niceTicks(lo, hi, f.width < 500 ? 3 : 5);
  const yt = diagonal ? xt : niceTicks(Math.min(...ys), Math.max(...ys));
  const x = (v) => f.x0 + ((v - xt[0]) / (xt[xt.length - 1] - xt[0] || 1)) * (f.x1 - f.x0);
  const y = (v) => f.y0 - ((v - yt[0]) / (yt[yt.length - 1] - yt[0] || 1)) * (f.y0 - f.y1);
  yAxis(f, yt, y, format);
  const ax = s("g", { class: "axis" });
  for (const t of xt) ax.append(s("text", { x: x(t), y: f.y0 + 18, "text-anchor": "middle", text: format(t) }));
  ax.append(s("text", { x: (f.x0 + f.x1) / 2, y: f.height - 6, "text-anchor": "middle", class: "axis-title", text: xLabel }));
  ax.append(s("text", { x: 12, y: (f.y0 + f.y1) / 2, transform: `rotate(-90 12 ${(f.y0 + f.y1) / 2})`, "text-anchor": "middle", class: "axis-title", text: yLabel }));
  f.svg.append(ax);
  if (diagonal) {
    const a = xt[0], b = xt[xt.length - 1];
    f.svg.append(s("line", { x1: x(a), y1: y(a), x2: x(b), y2: y(b), class: "refline" }));
  }
  const fill = color || css("--series-1");
  const sorted = [...points].sort((a, b) => (a.highlight ? 1 : 0) - (b.highlight ? 1 : 0));
  for (const p of sorted) {
    f.svg.append(s("circle", {
      class: "pop", style: `--i:${(((x(p.x) - f.x0) / (f.x1 - f.x0)) * 14).toFixed(1)}`,
      cx: x(p.x), cy: y(p.y), r: p.highlight ? 7 : 4.5,
      fill: p.highlight ? css("--ink") : fill, "fill-opacity": p.highlight ? 1 : 0.55,
      stroke: css("--surface"), "stroke-width": p.highlight ? 2 : 1,
    }));
  }
  // nearest-point hover layer
  const hit = s("rect", { x: f.x0, y: f.y1, width: f.x1 - f.x0, height: f.y0 - f.y1, fill: "transparent" });
  const ring = s("circle", { r: 9, class: "hover-ring", visibility: "hidden" });
  f.svg.append(ring, hit);
  const nearest = (evt) => {
    const r = f.svg.getBoundingClientRect();
    const px = ((evt.clientX - r.left) / r.width) * f.width, py = ((evt.clientY - r.top) / r.height) * f.height;
    let best = null, bd = Infinity;
    for (const p of points) {
      const d = (x(p.x) - px) ** 2 + (y(p.y) - py) ** 2;
      if (d < bd) { bd = d; best = p; }
    }
    return bd < 900 ? best : null;
  };
  const show = (p, e) => {
    if (!p) { ring.setAttribute("visibility", "hidden"); hideTip(); hit.style.cursor = ""; return; }
    ring.setAttribute("cx", x(p.x)); ring.setAttribute("cy", y(p.y)); ring.setAttribute("visibility", "visible");
    hit.style.cursor = p.onClick ? "pointer" : "";
    showTip(e, p.tipRows);
  };
  const ordered = [...points].sort((a,b) => a.x - b.x || a.y - b.y);
  inspect(f, ordered.length, (i,e) => show(ordered[i], e),
    ordered.some(p => p.onClick) ? i => ordered[i].onClick?.() : null);
  for (const event of ["pointerdown", "pointermove"]) hit.addEventListener(event, e => show(nearest(e), e));
  hit.addEventListener("pointerleave", e => { if (keyboard || e.pointerType === "touch") return; ring.setAttribute("visibility", "hidden"); hideTip(); });
  let tapped;
  hit.addEventListener("click", e => {
    const p = nearest(e);
    if (!p?.onClick) return;
    if (e.pointerType === "touch" && tapped !== p) {
      tapped = p;
      show(p, e);
      return;
    }
    hideTip();
    p.onClick();
  });
  if (ordered.some(p => p.onClick)) {
    f.svg.nextElementSibling.textContent = "← → to inspect, Enter to open";
  }
}

// ---- histogram ----------------------------------------------------------------
export function histogram(el, { values, binWidth, xFormat = (v) => v, label = "games", color, height = 220 }) {
  if (!values.length) return;
  const lo = Math.floor(Math.min(...values) / binWidth) * binWidth;
  const hi = Math.ceil((Math.max(...values) + 1e-9) / binWidth) * binWidth;
  const bins = [];
  for (let b = lo; b < hi; b += binWidth) bins.push({ from: b, to: b + binWidth, n: 0 });
  for (const v of values) bins[Math.min(bins.length - 1, Math.floor((v - lo) / binWidth))].n++;
  barChart(el, {
    height, color,
    bars: bins.map((b) => ({
      label: xFormat(b.from), value: b.n,
      tipRows: [{ value: `${b.n} ${label}` }, { value: `${xFormat(b.from)} to ${xFormat(b.to)}` }],
    })),
    yFormat: (v) => String(v),
  });
}

// ---- small multiple -------------------------------------------------------------
// A compact running-total line for one series, drawn on a y domain shared by its
// siblings so panels compare. points: [{x: Date ms, y, label?}], domain: [lo, hi].
export function sparkline(el, { points, color, domain, name, yFormat = (v) => v, xFormat = (v) => v, height = 120 }) {
  clear(el);
  if (!points.length) return;
  const width = el.clientWidth || 300;
  const f = { x0: 6, x1: width - 6, y0: height - 8, y1: 8, width, height };
  f.svg = s("svg", { viewBox: `0 0 ${width} ${height}`, width: "100%", height, class: "chart spark", role: "group", tabindex: 0 });
  el.append(f.svg);
  reveal(f.svg);
  const xs = points.map((p) => +p.x);
  const xmin = Math.min(...xs), xmax = Math.max(...xs);
  const [lo, hi] = domain;
  const x = (v) => (xmax === xmin ? (f.x0 + f.x1) / 2 : f.x0 + ((+v - xmin) / (xmax - xmin)) * (f.x1 - f.x0));
  const y = (v) => f.y0 - ((v - lo) / (hi - lo || 1)) * (f.y0 - f.y1);
  f.svg.append(s("line", { x1: f.x0, x2: f.x1, y1: y(0), y2: y(0), class: "baseline" }));
  const d = points.map((p, i) => `${i ? "L" : "M"}${x(p.x).toFixed(1)},${y(p.y).toFixed(1)}`).join("");
  if (points.length > 1) f.svg.append(
    s("path", { class: "area", fill: color, d: `${d}L${x(points.at(-1).x).toFixed(1)},${y(0)}L${x(points[0].x).toFixed(1)},${y(0)}Z` }),
    s("path", { class: "draw", pathLength: 1, d, fill: "none", stroke: color, "stroke-width": 2, "stroke-linejoin": "round", "stroke-linecap": "round" }));
  const last = points[points.length - 1];
  f.svg.append(s("circle", { class: "pop late", cx: x(last.x), cy: y(last.y), r: 4, fill: color, stroke: css("--surface"), "stroke-width": 2 }));
  const cross = s("line", { y1: f.y1, y2: f.y0, class: "crosshair", visibility: "hidden" });
  const dot = s("circle", { r: 5, class: "hover-ring", visibility: "hidden" });
  const hit = s("rect", { x: 0, y: 0, width, height, fill: "transparent" });
  f.svg.append(cross, dot, hit);
  const show = (i, evt) => {
    const p = points[i];
    cross.setAttribute("x1", x(p.x)); cross.setAttribute("x2", x(p.x)); cross.setAttribute("visibility", "visible");
    dot.setAttribute("cx", x(p.x)); dot.setAttribute("cy", y(p.y)); dot.setAttribute("visibility", "visible");
    showTip(evt, [{ value: xFormat(p.x) }, { color, value: yFormat(p.y), label: name }, ...(p.label ? [{ value: p.label }] : [])]);
  };
  const move = (evt) => {
    const r = f.svg.getBoundingClientRect();
    const px = ((evt.clientX - r.left) / r.width) * width;
    let best = 0;
    points.forEach((p, i) => { if (Math.abs(x(p.x) - px) < Math.abs(x(points[best].x) - px)) best = i; });
    show(best, evt);
  };
  inspect(f, points.length, show);
  f.svg.setAttribute("aria-label", `${name}: running units. Use left and right arrows to inspect values.`);
  hit.addEventListener("pointerdown", move);
  hit.addEventListener("pointermove", move);
  hit.addEventListener("pointerleave", (e) => {
    if (keyboard || e.pointerType === "touch") return;
    cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); hideTip();
  });
}
