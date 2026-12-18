// DOM + formatting helpers. All data text goes through textContent (never innerHTML).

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
export const fmt = {
  num: (x, d = 1) => (x == null || Number.isNaN(x) ? "—" : Number(x).toFixed(d)),
  signed: (x, d = 1) => (x == null || Number.isNaN(x) ? "—" : (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(x).toFixed(d)),
  pct: (x, d = 1) => (x == null || Number.isNaN(x) ? "—" : (x * 100).toFixed(d) + "%"),
  units: (x) => (x == null ? "—" : (x > 0 ? "+" : x < 0 ? "−" : "") + Math.abs(x).toFixed(1) + "u"),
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

export function card(title, subtitle, ...body) {
  return h("section", { class: "card" },
    title ? h("header", { class: "card-head" },
      h("h3", { text: title }), subtitle ? h("p", { class: "muted", text: subtitle }) : null) : null,
    ...body);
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
