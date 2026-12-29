// DOM + formatting helpers. All data text goes through textContent (never innerHTML).

import { info } from "./terms.js";

export function h(tag, attrs = {}, ...children) {
  const el = document.createElement(tag);
  setAttrs(el, attrs);
  append(el, children);
  return el;
}

const SVGNS = "http://www.w3.org/2000/svg";
export function s(tag, attrs = {}, ...children) {
  const el = document.createElementNS(SVGNS, tag);
  setAttrs(el, attrs);
  append(el, children);
  return el;
}

function setAttrs(el, attrs) {
  for (const [k, v] of Object.entries(attrs || {})) {
    if (v == null || v === false) continue;
    if (k === "class") el.setAttribute("class", v);
    else if (k === "style") el.style.cssText = v;
    else if (k === "text") el.textContent = v;
    else if (k.startsWith("on") && typeof v === "function") el.addEventListener(k.slice(2), v);
    else el.setAttribute(k, v === true ? "" : v);
  }
}

function append(el, children) {
  for (const c of children.flat(Infinity)) {
    if (c == null || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
}

export const $ = (sel, root = document) => root.querySelector(sel);

export function clear(el) {
  while (el.firstChild) el.removeChild(el.firstChild);
  return el;
}

// ---- formatting -------------------------------------------------------------
// How many rows a list opens with: nobody should have to press a button to see one more.
export const atFirst = (total, few) => (total <= few + 2 ? total : few);

export const fmt = {
  num: (x, d = 1) => (x == null || Number.isNaN(x) ? "—" : Number(x).toFixed(d)),
  signed: (x, d = 1) => { // a value that rounds to zero carries no sign
    if (x == null || Number.isNaN(x)) return "—";
    const t = Math.abs(x).toFixed(d);
    return (Number(t) === 0 ? "" : x > 0 ? "+" : "−") + t;
  },
  pct: (x, d = 1) => (x == null || Number.isNaN(x) ? "—" : (x * 100).toFixed(d).replace("-", "−") + "%"),
  units: (x) => (x == null ? "—" : fmt.signed(x) + "u"),
  line: (x) => (x == null ? "—" : x === 0 ? "PK" : (x > 0 ? "+" : "−") + Math.abs(x)),
  price: (p) => (p == null ? "" : p > 0 ? "+" + p : String(p)),
  ord: (n) => {
    const v = n % 100;
    return n + (v >= 11 && v <= 13 ? "th" : ["th", "st", "nd", "rd"][n % 10] || "th");
  },
};

const ET = "America/New_York";
export function tipTime(iso) {
  if (!iso) return "";
  return new Date(iso).toLocaleTimeString("en-US", { timeZone: ET, hour: "numeric", minute: "2-digit" }) + " ET";
}
// The Eastern calendar day of a moment, as the site writes dates (2026-12-28).
export const etDay = (iso) => new Date(iso).toLocaleDateString("en-CA", { timeZone: ET });
export function shortDate(isoDay) {
  const [y, m, d] = isoDay.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d, 12)).toLocaleDateString("en-US", { month: "short", day: "numeric", timeZone: "UTC" });
}
export function longDate(isoDay) {
  const [y, m, d] = isoDay.split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d, 12)).toLocaleDateString("en-US", {
    weekday: "long", month: "long", day: "numeric", year: "numeric", timeZone: "UTC",
  });
}
export function daysBetween(a, b) {
  return Math.round((Date.parse(b) - Date.parse(a)) / 86400000);
}

// ---- stats -----------------------------------------------------------------
export function normCdf(x) {
  // Abramowitz-Stegun erf approximation, plenty for display.
  const t = 1 / (1 + 0.3275911 * Math.abs(x) / Math.SQRT2);
  const y = 1 - (((((1.061405429 * t - 1.453152027) * t) + 1.421413741) * t - 0.284496736) * t + 0.254829592) * t * Math.exp(-(x * x) / 2);
  return x >= 0 ? (1 + y) / 2 : (1 - y) / 2;
}
export const payout = (price) => (price > 0 ? price / 100 : 100 / -price);
export const roiError = (x) => { // half-width of a flat-bet record's 95% ROI interval
  if (!x?.n || !x.w || !x.l) return null;
  const n = x.w + x.l, q = x.w / n, pay = (x.units + x.l) / x.w; // average win per unit staked
  return 1.96 * (1 + pay) * Math.sqrt((q * (1 - q)) / n);
};
export const mean = (xs) => (xs.length ? xs.reduce((a, b) => a + b, 0) / xs.length : null);

export function summarize(picks) {
  const g = picks.filter((p) => ["W", "L", "P"].includes(p.result));
  const w = g.filter((p) => p.result === "W").length;
  const l = g.filter((p) => p.result === "L").length;
  const risked = g.filter((p) => p.result !== "P").reduce((a, p) => a + p.units, 0);
  const profit = g.reduce((a, p) => a + (p.profit || 0), 0);
  const clvs = g.map((p) => p.clv).filter((x) => x != null);
  return {
    w, l, p: g.length - w - l, n: g.length,
    winPct: w + l ? w / (w + l) : null,
    profit, risked, roi: risked ? profit / risked : null,
    clv: clvs.length ? mean(clvs) : null,
  };
}

// ---- small UI pieces --------------------------------------------------------
export function tile(label, value, sub, tone) {
  return h("div", { class: "tile" },
    h("div", { class: "tile-label", text: label }),
    h("div", { class: "tile-value" + (tone ? " tone-" + tone : ""), text: value }),
    sub ? h("div", { class: "tile-sub", text: sub }) : null);
}

export function tone(x) {
  return x == null || x === 0 ? null : x > 0 ? "up" : "down";
}

// A half court seen from the baseline, drawn in feet and put through a simple camera.
export function court() {
  const p = (x, y) => { const k = 30 / (30 + y); return `${(600 + (x * 27) * k).toFixed(1)},${(430 - 1180 * (1 - k) * 0.52).toFixed(1)}`; };
  const line = (pts) => "M" + pts.map(([x, y]) => p(x, y)).join("L");
  const arc = (cx, cy, r, a, b) => Array.from({ length: 41 }, (_, i) => { const t = a + ((b - a) * i) / 40; return [cx + r * Math.cos(t), cy + r * Math.sin(t)]; });
  const d = [
    line([[-25, 0], [25, 0], [25, 47], [-25, 47], [-25, 0]]), line([[-8, 0], [-8, 19], [8, 19], [8, 0]]),
    line(arc(0, 19, 6, 0, 2 * Math.PI)), line(arc(0, 47, 6, Math.PI, 2 * Math.PI)), line(arc(0, 5.25, 0.75, 0, 2 * Math.PI)), line([[-3, 4], [3, 4]]),
    line([[-22, 0], [-22, 9], ...arc(0, 5.25, 22.3, Math.PI - 0.17, 0.17), [22, 9], [22, 0]]),
  ].join("");
  return s("svg", { class: "court", viewBox: "0 0 1200 440", preserveAspectRatio: "xMidYMax slice", "aria-hidden": "true" },
    s("path", { d, fill: "none", stroke: "currentColor", "stroke-width": 4, "stroke-linejoin": "round" }));
}

// A title and its line of text. A subtitle can be [short, long]: the short part shows (or nothing), the long
// part waits behind the "i".
export function titled(tag, title, subtitle, cls = "") {
  const [say, more] = Array.isArray(subtitle) ? subtitle : [subtitle];
  return [h(tag, {}, title, more ? info(title, more) : null), say ? h("p", { class: cls, text: say }) : null];
}

// The panel that opens a view: title, facts, then that view's signature graphic.
// facts: [[label, value, class?]]
export function stage(title, subtitle, facts, ...body) {
  return h("section", { class: "stage" }, court(),
    h("div", { class: "stage-head" },
      h("div", {}, titled("h2", title, subtitle)),
      facts?.length ? h("dl", { class: "facts" }, facts.map(([k, v, c]) => h("div", {}, h("dt", { text: k }), h("dd", { class: c || "", text: v })))) : null),
    ...body);
}

export function card(title, subtitle, ...body) {
  return h("section", { class: "card" },
    title ? h("header", { class: "card-head" },
      titled("h3", title, subtitle, "muted")) : null,
    ...body);
}

// A section behind one line, built the first time it opens, because a chart needs its width.
export function fold(title, build, { open = false, id = null } = {}) {
  const el = h("details", { class: "card fold-card tuck", id }, h("summary", { text: title }));
  el.addEventListener("toggle", () => { if (el.open && el.children.length < 2) el.append(...[build()].flat().filter(Boolean)); });
  el.open = open;
  return el;
}

export function empty(msg) {
  return h("div", { class: "empty" }, h("p", { text: msg }));
}

export function segmented(options, value, onChange) {
  const wrap = h("div", { class: "seg", role: "tablist" });
  for (const [val, label] of options) {
    wrap.append(h("button", {
      class: val === value ? "on" : "", type: "button", role: "tab",
      "aria-selected": val === value ? "true" : "false",
      onclick: () => onChange(val), text: label,
    }));
  }
  return wrap;
}

export function resultBadge(r) {
  const label = { W: "Win", L: "Loss", P: "Push", void: "Void", pending: "Pending" }[r] || r;
  return h("span", { class: "badge badge-" + r }, h("span", { class: "dot" }), label);
}

export function downloadCsv(name, rows) {
  if (!rows.length) return;
  const cols = Object.keys(rows[0]);
  const esc = (v) => {
    const t = v == null ? "" : String(v);
    return /[",\n]/.test(t) ? '"' + t.replace(/"/g, '""') + '"' : t;
  };
  const csv = [cols.join(","), ...rows.map((r) => cols.map((c) => esc(r[c])).join(","))].join("\n");
  const a = h("a", { href: URL.createObjectURL(new Blob([csv], { type: "text/csv" })), download: name });
  document.body.append(a);
  a.click();
  a.remove();
}

// The export's `{cols, rows}` back into objects (quant/site/export.py `as_table`).
export function untable({ cols, rows }) {
  const read = (names, row) => row && Object.fromEntries(names.map((c, i) => Array.isArray(c) ? [c[0], read(c[1], row[i])] : [c, row[i]]));
  return rows.map((row) => read(cols, row));
}
