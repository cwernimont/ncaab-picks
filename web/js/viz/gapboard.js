// The gap board: one ball per game, dropped onto the point where the model disagrees with the
// line. x is exact (model minus DraftKings, in points); height is only stacking. Left of zero
// the model leans to the road team (or the under), right of it to the home team (or the over).
import { h, s, clear, fmt, tipTime } from "../util.js";
import { inspect, showTip, hideTip } from "../charts.js";
import { drop, hop } from "../motion.js";

const num = Number.isFinite;
export const LIVE = new Set(["STATUS_IN_PROGRESS", "STATUS_HALFTIME", "STATUS_END_PERIOD"]);
export const lineOf = (g) => g.close || g.first || {};
// Points the model sits toward the home team / the over, against the current line.
export function gapOf(g, market) {
  const c = lineOf(g), m = g.model || {};
  if (market === "total") return num(m.total) && num(c.total) ? m.total - c.total : null;
  return num(m.home_line) && num(c.home_spread) ? c.home_spread - m.home_line : null;
}
export function lean(g, market, gap) {
  if (!gap) return "No gap";
  const side = market === "total" ? (gap > 0 ? "over" : "under") : gap > 0 ? g.home : g.away;
  return `${fmt.num(Math.abs(gap))} pts toward ${market === "total" ? "the " : ""}${side}`;
}

// Rest each ball as low as it can go without overlapping one already placed.
function settle(xs, r, mid) {
  const placed = [];
  for (const [i, x] of xs.map((x, i) => [i, x]).sort((a, b) => Math.abs(a[1] - mid) - Math.abs(b[1] - mid))) {
    const near = placed.filter((q) => Math.abs(q.x - x) < 2 * r);
    const y = [r, ...near.map((q) => q.y + Math.sqrt(4 * r * r - (q.x - x) ** 2))].sort((a, b) => a - b)
      .find((v) => near.every((q) => (q.x - x) ** 2 + (q.y - v) ** 2 >= 4 * r * r - 1e-6));
    placed.push({ i, x, y });
  }
  return placed.sort((a, b) => a.i - b.i);
}

// `pick(g, market)` names the paper pick on a game, if any; its ball wears a ring.
export function gapBoard(el, games, market, open, pick = () => null) {
  clear(el);
  const rows = games.map((g) => ({ g, gap: gapOf(g, market) })).filter((r) => r.gap != null).sort((a, b) => a.gap - b.gap);
  if (!rows.length) {
    el.append(h("p", { class: "sub", text: `No ${market} lines on the board yet. DraftKings posts most of them the evening before.` }));
    return;
  }
  const W = el.clientWidth || 900, small = W < 560, H = small ? 270 : 330, floor = H - 52, pad = small ? 18 : 34;
  const reach = Math.max(4, Math.ceil(Math.max(...rows.map((r) => Math.abs(r.gap))) + 0.5));
  const x = (v) => W / 2 + (v / reach) * (W / 2 - pad);
  let r = small ? 13 : 17, spots;
  do { spots = settle(rows.map((q) => x(q.gap)), r, W / 2); } while (Math.max(...spots.map((q) => q.y)) + r > floor - 16 && --r > 4);

  const svg = s("svg", { class: "chart", viewBox: `0 0 ${W} ${H}`, width: "100%", height: H, role: "group", tabindex: 0 });
  svg.append(s("defs", {},
    s("radialGradient", { id: "shine", cx: 0.34, cy: 0.27, r: 0.85 },
      s("stop", { offset: 0, "stop-color": "#fff", "stop-opacity": 0.62 }), s("stop", { offset: 0.42, "stop-color": "#fff", "stop-opacity": 0 }),
      s("stop", { offset: 1, "stop-color": "#000", "stop-opacity": 0.42 }))));
  const step = reach > 14 ? 5 : reach > 6 ? 2 : 1;
  for (let v = -Math.floor(reach / step) * step; v <= reach; v += step) {
    svg.append(s("line", { x1: x(v), x2: x(v), y1: floor, y2: floor + 6, class: "baseline" }),
      s("text", { x: x(v), y: floor + 22, "text-anchor": "middle", text: v ? Math.abs(v) : "0" }));
  }
  svg.append(s("line", { x1: pad - 12, x2: W - pad + 12, y1: floor, y2: floor, class: "baseline" }),
    s("line", { x1: x(0), x2: x(0), y1: 6, y2: floor, class: "refline" }));
  const ends = market === "total" ? ["← Model expects fewer points", "Model expects more →"] : ["← Model likes the road team", "Model likes the home team →"];
  svg.append(s("text", { x: pad - 12, y: H - 6, class: "ends", text: small ? ends[0].replace("Model ", "").replace("expects ", "") : ends[0] }),
    s("text", { x: W - pad + 12, y: H - 6, "text-anchor": "end", class: "ends", text: small ? ends[1].replace("Model ", "").replace("expects ", "") : ends[1] }));

  const balls = rows.map(({ g, gap }, i) => {
    const { y, x: cx } = spots[i], done = g.result || LIVE.has(g.status);
    const skin = s("g", { class: "skin" },
      s("circle", { r: r - 0.75, fill: gap < 0 ? "var(--series-1)" : gap > 0 ? "var(--series-2)" : "var(--axis)" }));
    if (r >= 9) skin.append(s("path", { transform: `rotate(${(i * 47) % 180}) scale(${(r - 0.75) / 15.5})`, fill: "none", stroke: "#000", "stroke-opacity": 0.34, "stroke-width": 1.4,
      d: "M0 -15.5V15.5M-15.5 0H15.5M-10.8 -10.8C-4.6 -4.8 -4.6 4.8 -10.8 10.8M10.8 -10.8C4.6 -4.8 4.6 4.8 10.8 10.8" }));
    skin.append(s("circle", { r: r - 0.75, fill: "url(#shine)" }));
    if (pick(g, market)) skin.append(s("circle", { r: r - 1.5, class: "pick-ring" }));
    const ball = s("g", { class: "ball" + (done ? " done" : ""), transform: `translate(${cx.toFixed(1)} ${(floor - y).toFixed(1)})` }, skin);
    svg.append(ball);
    drop(skin, { height: floor - y + 40, delay: 120 + ((i * 7919) % rows.length) * (900 / rows.length) });
    return { ball, skin, g, gap };
  });

  let lit = null;
  const light = (i, evt) => {
    const b = balls[i];
    if (lit !== b) { lit?.ball.classList.remove("lit"); lit = b; b.ball.classList.add("lit"); hop(b.skin, r * 0.8); }
    const c = lineOf(b.g), total = market === "total";
    showTip(evt, [{ value: `${b.g.away} at ${b.g.home}` }, { value: b.g.result ? "Final" : LIVE.has(b.g.status) ? "Under way" : tipTime(b.g.tipoff) },
      { value: total ? fmt.num(b.g.model.total) : fmt.line(+b.g.model.home_line.toFixed(1)), label: total ? "model total" : `model line, ${b.g.home}` },
      { value: total ? String(c.total) : fmt.line(c.home_spread), label: "DraftKings" }, { value: lean(b.g, market, b.gap) },
      ...(pick(b.g, market) ? [{ value: pick(b.g, market), label: "paper pick" }] : [])]);
  };
  const off = () => { lit?.ball.classList.remove("lit"); lit = null; hideTip(); };
  const at = (e) => {
    const b = svg.getBoundingClientRect(), px = ((e.clientX - b.left) / b.width) * W, py = ((e.clientY - b.top) / b.height) * H;
    let best = -1, bd = (r + 9) ** 2;
    spots.forEach((q, i) => { const d = (q.x - px) ** 2 + (floor - q.y - py) ** 2; if (d < bd) { bd = d; best = i; } });
    return best;
  };
  let armed = -1; // on touch the first tap reads, the second opens
  svg.addEventListener("pointermove", (e) => { const i = at(e); if (i < 0) off(); else light(i, e); });
  svg.addEventListener("pointerleave", (e) => { if (e.pointerType !== "touch") off(); });
  svg.addEventListener("click", (e) => {
    const i = at(e);
    if (i < 0) return;
    if (e.pointerType === "touch" && armed !== i) { armed = i; return light(i, e); }
    hideTip();
    open(balls[i].g);
  });
  el.append(svg, h("small", { class: "inspect", text: "← → to inspect, Enter to open" }));
  inspect({ svg }, balls.length, light, (i) => open(balls[i].g));
  svg.setAttribute("aria-label", `Model minus DraftKings ${market}, ${rows.length} games, from the largest gap toward the ${market === "total" ? "under" : "road team"} to the largest toward the ${market === "total" ? "over" : "home team"}. Arrow keys inspect, Enter opens.`);
}
