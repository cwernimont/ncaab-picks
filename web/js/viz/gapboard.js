// The gap board: one ball per game, dropped onto the point where the model disagrees with the
// line. x is exact (model minus DraftKings, in points); height is only stacking. Left of zero
// the model leans to the road team (or the under), right of it to the home team (or the over).
// Once games end, "what happened" rolls each ball to where the final landed against the same line,
// turning green if the model leaned the right way and red if it didn't. Orange hasn't finished yet.
import { h, s, clear, fmt, tipTime } from "../util.js";
import { inspect, showTip, hideTip } from "../charts.js";
import { drop, hop, reduced, roll } from "../motion.js";
import { abbr } from "../crest.js";
import { phase, scoreOf } from "../score.js";

const num = Number.isFinite;
export const lineOf = (g) => g.close || g.first || {};
// Points the model sits toward the home team / the over, against the current line.
export function gapOf(g, market) {
  const c = lineOf(g), m = g.model || {};
  if (market === "total") return num(m.total) && num(c.total) ? m.total - c.total : null;
  return num(m.home_line) && num(c.home_spread) ? c.home_spread - m.home_line : null;
}
// The same measure for the final score: points the home team beat the spread by / the game beat the total by.
export function landed(g, market) {
  const c = lineOf(g), f = scoreOf(g);
  if (!f?.final) return null;
  if (market === "total") return num(c.total) ? f.away + f.home - c.total : null;
  return num(c.home_spread) ? f.home - f.away + c.home_spread : null;
}
// Did our lean hold up? 1 yes, -1 no, 0 neither (no gap, or landed on the line); null until it's final.
export function verdict(g, market) {
  const gap = gapOf(g, market), end = landed(g, market);
  return gap == null || end == null ? null : Math.sign(gap * end);
}
export const outcomeColor = (v) => (v == null ? "var(--ball)" : v > 0 ? "var(--good)" : v < 0 ? "var(--bad)" : "var(--axis)");
const MARKS = { 1: "M-5.2 .4L-1.6 4L5.4 -3.8", [-1]: "M-4 -4L4 4M4 -4L-4 4" };
export function lean(g, market, gap) {
  if (!gap) return "No gap";
  const side = market === "total" ? (gap > 0 ? "over" : "under") : gap > 0 ? g.home : g.away;
  return `${fmt.num(Math.abs(gap))} pts toward ${market === "total" ? "the " : ""}${side}`;
}

// Rest each ball as low as it can go without overlapping one already placed.
export function settle(xs, r, mid) {
  const placed = [];
  for (const [i, x] of xs.map((x, i) => [i, x]).sort((a, b) => Math.abs(a[1] - mid) - Math.abs(b[1] - mid))) {
    const near = placed.filter((q) => Math.abs(q.x - x) < 2 * r);
    const y = [r, ...near.map((q) => q.y + Math.sqrt(4 * r * r - (q.x - x) ** 2))].sort((a, b) => a - b)
      .find((v) => near.every((q) => (q.x - x) ** 2 + (q.y - v) ** 2 >= 4 * r * r - 1e-6));
    placed.push({ i, x, y });
  }
  return placed.sort((a, b) => a.i - b.i);
}

// `pick(g, market)` names the paper pick on a game, if any; its ball wears a ring. `result`
// shows finals where they landed. A handful of games get big balls with their names on.
export function gapBoard(el, games, market, { D, open, pick = () => null, result = false, still = false }) {
  clear(el);
  const total = market === "total";
  const rows = games.map((g) => ({ g, gap: gapOf(g, market), end: result ? landed(g, market) : null }))
    .filter((r) => r.gap != null && (!result || r.end != null)).map((r) => ({ ...r, at: result ? r.end : r.gap })).sort((a, b) => a.at - b.at);
  if (!rows.length) {
    el.append(h("p", { class: "sub", text: result ? `No finals with a ${market} line yet.` : `No ${market} lines on the board yet. DraftKings posts most of them the evening before.` }));
    return;
  }
  const few = rows.length <= 8;
  const W = el.clientWidth || 900, small = W < 560, H = few ? (small ? 220 : 250) : small ? 270 : 330, floor = H - 52, pad = few ? (small ? 44 : 70) : small ? 18 : 34;
  const reach = Math.max(4, Math.ceil(Math.max(...rows.map((r) => Math.abs(r.at))) + 0.5));
  const x = (v) => W / 2 + (v / reach) * (W / 2 - pad);
  let r = few ? (small ? 21 : 30) : small ? 13 : 17, spots;
  do { spots = settle(rows.map((q) => x(q.at)), r, W / 2); } while (Math.max(...spots.map((q) => q.y)) + r > floor - (few ? 30 : 16) && --r > 4);
  const from = result ? settle(rows.map((q) => x(q.gap)), r, W / 2) : null;
  // Leans bunch up near zero, so the pile they start from is pressed down to fit the board.
  const peak = from ? Math.max(...from.map((q) => q.y)) - r : 0, press = Math.min(1, (floor - 16 - 2 * r) / (peak || 1));
  from?.forEach((q) => { q.y = r + (q.y - r) * press; });

  const svg = s("svg", { class: "chart", viewBox: `0 0 ${W} ${H}`, width: "100%", height: H, role: "group", tabindex: 0 });
  svg.append(s("defs", {},
    s("radialGradient", { id: "shine", cx: 0.34, cy: 0.27, r: 0.85 },
      s("stop", { offset: 0, "stop-color": "#fff", "stop-opacity": 0.72 }), s("stop", { offset: 0.46, "stop-color": "#fff", "stop-opacity": 0 }),
      s("stop", { offset: 1, "stop-color": "#1a2130", "stop-opacity": 0.18 }))));
  const step = reach > 30 ? 10 : reach > 14 ? 5 : reach > 6 ? 2 : 1;
  for (let v = -Math.floor(reach / step) * step; v <= reach; v += step) {
    svg.append(s("line", { x1: x(v), x2: x(v), y1: floor, y2: floor + 6, class: "baseline" }),
      s("text", { x: x(v), y: floor + 22, "text-anchor": "middle", text: v ? Math.abs(v) : "0" }));
  }
  svg.append(s("line", { x1: 6, x2: W - 6, y1: floor, y2: floor, class: "baseline" }),
    s("line", { x1: x(0), x2: x(0), y1: 6, y2: floor, class: "refline" }));
  const ends = result ? (total ? ["← Fewer points than the line", "More →"] : ["← Road team beat the spread", "Home team beat it →"])
    : total ? ["← Model expects fewer points", "Model expects more →"] : ["← Model likes the road team", "Model likes the home team →"];
  const cut = (t) => (small ? t.replace("Model ", "").replace("expects ", "").replace(" team beat the spread", " covered").replace("Home team beat it", "Home covered").replace(" than the line", "") : t);
  svg.append(s("text", { x: 6, y: H - 6, class: "ends", text: cut(ends[0]) }), s("text", { x: W - 6, y: H - 6, "text-anchor": "end", class: "ends", text: cut(ends[1]) }));

  const boxes = [];
  const balls = rows.map(({ g, gap, end }, i) => {
    const { y, x: cx } = spots[i], ph = phase(g), seams = s("g");
    const v = verdict(g, market), won = outcomeColor(v), disc = s("circle", { r: r - 0.75, fill: won });
    const skin = s("g", { class: "skin" }, disc, seams), lines = s("g", { opacity: v == null ? 1 : 0 });
    if (r >= 9) seams.append(lines);
    lines.append(s("path", { transform: `rotate(${(i * 47) % 180}) scale(${(r - 0.75) / 15.5})`, fill: "none", stroke: "#000", "stroke-opacity": 0.2, "stroke-width": 1.4,
      d: "M0 -15.5V15.5M-15.5 0H15.5M-10.8 -10.8C-4.6 -4.8 -4.6 4.8 -10.8 10.8M10.8 -10.8C4.6 -4.8 4.6 4.8 10.8 10.8" }));
    skin.append(s("circle", { r: r - 0.75, fill: "url(#shine)" }));
    const mark = v ? s("path", { class: "verdict", d: MARKS[v], transform: `scale(${(r / 13).toFixed(2)})` }) : null;
    if (mark) skin.append(mark);
    if (pick(g, market)) skin.append(s("circle", { r: r - 1.5, class: "pick-ring" }));
    const ball = s("g", { class: "ball" + (!result && v == null && ph !== "next" ? " done" : "") + (ph === "live" ? " on" : ""), transform: `translate(${cx.toFixed(1)} ${(floor - y).toFixed(1)})` }, skin);
    svg.append(ball);
    if (few) {
      // Named above the ball, or beside it when another ball or name is in the way.
      const name = `${abbr(D, g.away)} at ${abbr(D, g.home)}`, w = name.length * 7.6;
      const hit = (b) => boxes.some((q) => b[0] < q[0] + q[2] && b[0] + b[2] > q[0] && Math.abs(b[1] - q[1]) < 16) ||
        spots.some((q, k) => k !== i && q.x + r > b[0] && q.x - r < b[0] + b[2] && Math.abs(floor - q.y - b[1] + 4) < r + 8) || b[0] < 2 || b[0] + b[2] > W - 2;
      const spot = [[cx - w / 2, floor - y - r - 9], [cx + r + 7, floor - y + 5], [cx - r - 7 - w, floor - y + 5]].find(([bx, by]) => !hit([bx, by, w]));
      if (spot) { boxes.push([spot[0], spot[1], w]); svg.append(s("text", { class: "ball-name", x: spot[0] + w / 2, y: spot[1], "text-anchor": "middle", text: name })); }
    }
    if (result && !still) roll(ball, seams, [from[i].x, floor - from[i].y], [cx, floor - y], r, 350 + (i % 12) * 45);
    else if (!still) drop(skin, { height: floor - y + 40, delay: 120 + ((i * 7919) % rows.length) * (900 / Math.max(6, rows.length)) });
    if (result && !still && !reduced() && disc.animate) {
      // It rolls as an orange basketball, and takes its color where it lands.
      const t = { duration: 1500, delay: 350 + (i % 12) * 45, fill: "backwards" };
      disc.animate([{ fill: "var(--ball)" }, { fill: "var(--ball)", offset: 0.55 }, { fill: won }], t);
      lines.animate([{ opacity: 1 }, { opacity: 1, offset: 0.55 }, { opacity: 0 }], t);
      mark?.animate([{ opacity: 0 }, { opacity: 0, offset: 0.6 }, { opacity: 1 }], t);
    }
    return { ball, skin, g, gap, end };
  });

  const read = h("div", { class: "board-read", hidden: true });
  const reading = (b) => {
    const c = lineOf(b.g), f = scoreOf(b.g), ph = phase(b.g), p = pick(b.g, market);
    return [{ value: `${b.g.away} at ${b.g.home}` },
      { value: f ? `${f.away}-${f.home}` : ph === "next" ? tipTime(b.g.tipoff) : ph === "waiting" ? "Awaiting the final" : ph === "off" ? "Called off" : "Under way", label: f ? (f.final ? "final" : f.text) : "" },
      { value: total ? fmt.num(b.g.model.total) : fmt.line(+b.g.model.home_line.toFixed(1)), label: total ? "model total" : `model line, ${b.g.home}` },
      { value: total ? String(c.total) : fmt.line(c.home_spread), label: "DraftKings" }, { value: lean(b.g, market, b.gap), label: result ? "was our lean" : "" },
      ...(b.end == null ? [] : [{ value: b.end === 0 ? "Right on the line" : `${fmt.num(Math.abs(b.end))} pts toward ${total ? (b.end > 0 ? "the over" : "the under") : b.end > 0 ? b.g.home : b.g.away}`, label: "is where it landed" }]),
      ...({ 1: [{ value: "✓ Our lean was right" }], [-1]: [{ value: "✕ Our lean was wrong" }] }[verdict(b.g, market)] || []),
      ...(p ? [{ value: p, label: "paper pick" }] : [])];
  };
  let lit = null;
  const light = (i, evt, touch = false) => {
    const b = balls[i];
    if (lit !== b) { lit?.ball.classList.remove("lit"); lit = b; b.ball.classList.add("lit"); hop(b.skin, r * 0.8); }
    if (!touch) return showTip(evt, reading(b));
    const [name, ...facts] = reading(b);
    read.hidden = false;
    read.replaceChildren(h("b", { text: name.value }), h("p", { text: facts.map((q) => [q.label === "model total" || q.label.startsWith("model line") || q.label === "DraftKings" || q.label === "paper pick" ? q.label + " " + q.value : q.value + (q.label ? " " + q.label : "")][0]).join(" · ") }),
      h("button", { type: "button", class: "btn", onclick: () => open(b.g), text: "Open this game" }));
  };
  const off = () => { lit?.ball.classList.remove("lit"); lit = null; hideTip(); };
  const at = (e) => {
    const b = svg.getBoundingClientRect(), px = ((e.clientX - b.left) / b.width) * W, py = ((e.clientY - b.top) / b.height) * H;
    let best = -1, bd = (r + 9) ** 2;
    spots.forEach((q, i) => { const d = (q.x - px) ** 2 + (floor - q.y - py) ** 2; if (d < bd) { bd = d; best = i; } });
    return best;
  };
  svg.addEventListener("pointermove", (e) => { if (e.pointerType === "touch") return; const i = at(e); if (i < 0) off(); else light(i, e); });
  svg.addEventListener("pointerleave", (e) => { if (e.pointerType !== "touch") off(); });
  svg.addEventListener("click", (e) => { // a tap reads the ball under the board; a click opens the game
    const i = at(e);
    if (i < 0) return;
    if (e.pointerType === "touch") return light(i, e, true);
    hideTip();
    open(balls[i].g);
  });
  el.append(svg, read, h("small", { class: "inspect", text: "← → to inspect, Enter to open" }));
  inspect({ svg }, balls.length, light, (i) => open(balls[i].g));
  svg.setAttribute("aria-label", `${result ? "Final score minus" : "Model minus"} DraftKings ${market}, ${rows.length} games, from the largest gap toward the ${total ? "under" : "road team"} to the largest toward the ${total ? "over" : "home team"}. Arrow keys inspect, Enter opens.`);
}
