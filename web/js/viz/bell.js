// Drag the line: the model's spread of final margins as a curve, cut by a line you can move.
// Left of the cut the road team covers (blue), right of it the home team does (orange).
import { h, s, clear, fmt, normCdf, segmented } from "../util.js";
import { drop } from "../motion.js";

// `actual` (home minus away) drops a ball where a finished game really landed: green if our side of
// DraftKings' line covered, red if it didn't.
export function bell(el, { margin, sigma, home, away, market, actual = null }) {
  clear(el);
  const W = el.clientWidth || 900, small = W < 560, H = small ? 210 : 250, base = H - 34, top = actual == null ? 26 : 46;
  const span = Math.max(3 * sigma, Math.abs(margin) + 2.2 * sigma, Math.abs(actual ?? 0) + 6), lo = -span, hi = span;
  const x = (m) => ((m - lo) / (hi - lo)) * W, pdf = (m) => Math.exp(-(((m - margin) / sigma) ** 2) / 2), y = (m) => base - pdf(m) * (base - top);
  const area = (a, b) => { const n = 60; let d = `M${x(a).toFixed(1)},${base}`; for (let i = 0; i <= n; i++) { const m = a + ((b - a) * i) / n; d += `L${x(m).toFixed(1)},${y(m).toFixed(1)}`; } return d + `L${x(b).toFixed(1)},${base}Z`; };
  // The line is the home spread; the home team covers when margin + line > 0.
  let line = market ?? 0;
  const left = s("path", { class: "half", fill: "var(--series-1)" }), right = s("path", { class: "half", fill: "var(--series-2)" });
  const cut = s("line", { class: "thresh", y1: 8, y2: base }), grip = s("circle", { class: "grip", r: 11, cy: base });
  const hold = s("rect", { y: 0, width: 56, height: H, fill: "transparent" }), handle = s("g", { class: "handle" }, cut, grip, hold);
  const svg = s("svg", { class: "chart", viewBox: `0 0 ${W} ${H}`, width: "100%", height: H, tabindex: 0, role: "slider", "aria-label": `Spread for ${home}`, "aria-valuemin": -40, "aria-valuemax": 40 }, left, right);
  for (let m = Math.ceil(lo / 10) * 10; m <= hi; m += small ? 20 : 10) if (x(m) > (small ? 24 : 34) && x(m) < W - (small ? 24 : 34)) svg.append(s("text", { x: x(m), y: H - 6, "text-anchor": "middle", text: m === 0 ? "Tie" : (m < 0 ? "Road by " : "Home by ").replace(/ by /, small ? " " : " by ") + Math.abs(m) }));
  svg.append(s("line", { x1: 0, x2: W, y1: base, y2: base, class: "baseline" }), handle);
  const A = h("div"), B = h("div"), seg = h("div", { class: "filters", style: "margin:12px 0 0" });
  const draw = () => {
    const cutAt = Math.max(lo, Math.min(hi, -line)), p = 1 - normCdf((-line - margin) / sigma);
    left.setAttribute("d", area(lo, cutAt)); right.setAttribute("d", area(cutAt, hi));
    for (const k of ["x1", "x2"]) cut.setAttribute(k, x(cutAt));
    grip.setAttribute("cx", x(cutAt)); hold.setAttribute("x", x(cutAt) - 28);
    const say = (team, l) => (line === 0 ? `${team} win` : `${team} ${fmt.line(l)}`);
    A.replaceChildren(h("b", { text: fmt.pct(1 - p, 0) }), say(away, -line));
    B.replaceChildren(h("b", { text: fmt.pct(p, 0) }), say(home, line));
    svg.setAttribute("aria-valuenow", line);
    svg.setAttribute("aria-valuetext", `${home} ${fmt.line(line)}: ${fmt.pct(p, 0)} to cover, ${away} ${fmt.pct(1 - p, 0)}`);
    const fair = Math.round(-margin * 2) / 2;
    const stops = [["0", "To win"], ...(market == null || market === 0 ? [] : [[String(market), `DraftKings ${fmt.line(market)}`]]), ...(fair === market || fair === 0 ? [] : [[String(fair), `Model ${fmt.line(fair)}`]])];
    seg.replaceChildren(segmented(stops, String(line), (v) => { line = Number(v); draw(); }), h("span", { class: "small muted", text: "or drag the line" }));
  };
  let held = false;
  const move = (e) => { const b = svg.getBoundingClientRect(); line = Math.round(-(lo + ((e.clientX - b.left) / b.width) * (hi - lo)) * 2) / 2 || 0; line = Math.max(-40, Math.min(40, line)); draw(); };
  svg.addEventListener("pointerdown", (e) => { held = true; svg.setPointerCapture(e.pointerId); move(e); });
  svg.addEventListener("pointermove", (e) => { if (held) move(e); });
  for (const t of ["pointerup", "pointercancel", "lostpointercapture"]) svg.addEventListener(t, () => { held = false; });
  svg.addEventListener("keydown", (e) => {
    const by = { ArrowLeft: 0.5, ArrowDown: 0.5, ArrowRight: -0.5, ArrowUp: -0.5 }[e.key];
    if (!by) return;
    e.preventDefault(); line = Math.max(-40, Math.min(40, line + by)); draw();
  });
  draw();
  let note = null;
  if (actual != null) {
    // How often would a miss at least this big happen, if the curve is right?
    const z = Math.abs(actual - margin) / sigma, p = 2 * (1 - normCdf(z)), off = fmt.num(Math.abs(actual - margin)).replace(/\.0$/, "");
    const won = market == null ? 0 : Math.sign((margin + market) * (actual + market));
    const skin = s("g", {}, s("circle", { r: 12, fill: won > 0 ? "var(--good)" : won < 0 ? "var(--bad)" : "var(--axis)" }), s("path", { transform: "rotate(24) scale(.77)", fill: "none", stroke: "#000", "stroke-opacity": 0.3, "stroke-width": 1.5, d: "M0 -15.5V15.5M-15.5 0H15.5M-10.8 -10.8C-4.6 -4.8 -4.6 4.8 -10.8 10.8M10.8 -10.8C4.6 -4.8 4.6 4.8 10.8 10.8" }));
    svg.append(s("g", { class: "landed", transform: `translate(${x(actual).toFixed(1)} ${(y(actual) - 13).toFixed(1)})` }, skin));
    drop(skin, { height: Math.max(40, y(actual) + 10), delay: 500, keep: 0.3, bounces: 4 });
    note = h("p", { class: "bell-note" }, h("b", { text: actual === 0 ? "Finished level" : `${actual > 0 ? home : away} by ${Math.abs(actual)}` }),
      `${won > 0 ? " · ✓ our side covered" : won < 0 ? " · ✕ our side didn't cover" : ""} · ${off} points from our number. ${p > 0.5 ? "Right in the thick of the curve." : `By our own curve, a miss this big comes along about 1 game in ${Math.max(2, Math.round(1 / Math.max(p, 0.001)))}.`}`);
  }
  el.append(h("div", { class: "odds" }, A, B), h("div", { class: "bell" }, svg), ...(note ? [note] : []), seg);
}
