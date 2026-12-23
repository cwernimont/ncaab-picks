// The margins of a wide screen: a coach's whiteboard and an analyst's notebook, drawn in ink and
// left out of focus. Plays run, equations get written, a brain ticks over. Two canvases, one per
// margin, sit behind everything (css/app.css .wing sets the size, the 30% and the fade under the
// panes). They drift a little, follow the scroll at a fraction of its speed and lean with the mouse.
// Decoration only: no data, hidden from screen readers, nothing on phones, still for reduced motion.
import { reduced } from "../motion.js";

const TAU = Math.PI * 2, ROOM = "(min-width: 1100px) and (hover: hover) and (pointer: fine)";
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v));
const ease = (u) => { u = clamp(u); return u * u * (3 - 2 * u); };
const between = (t, a, b) => clamp((t - a) / (b - a));
const mix = (p, q, k) => [p[0] + (q[0] - p[0]) * k, p[1] + (q[1] - p[1]) * k];
const dist = (p, q) => Math.hypot(q[0] - p[0], q[1] - p[1]);
const noise = (n) => { const v = Math.sin(n * 127.1 + 11.7) * 43758.5453; return v - Math.floor(v); };

// ---- a pencil. Scenes draw in a box from -50 to 50; `px` keeps every line the same weight.
let ctx, px = 1, ink = "#000", orange = "#c60";
const weight = (w = 1.8) => { ctx.lineWidth = w * px; };
function arc(a, via, b, n = 26) { // a bend from a to b, pulled toward via
  return Array.from({ length: n + 1 }, (_, i) => { const k = i / n; return mix(mix(a, via, k), mix(via, b, k), k); });
}
const ring = (x, y, r, a = 0, b = TAU, n = 36) => Array.from({ length: n + 1 }, (_, i) => { const k = a + ((b - a) * i) / n; return [x + r * Math.cos(k), y + r * Math.sin(k)]; });
function along(pts, k) { // the point a share k of the way down a line, and the heading there
  let left = clamp(k) * pts.slice(1).reduce((s, p, i) => s + dist(pts[i], p), 0);
  for (let i = 1; i < pts.length; i++) {
    const d = dist(pts[i - 1], pts[i]);
    if (left <= d || i === pts.length - 1) return { at: mix(pts[i - 1], pts[i], d ? clamp(left / d) : 0), i, dir: Math.atan2(pts[i][1] - pts[i - 1][1], pts[i][0] - pts[i - 1][0]) };
    left -= d;
  }
}
function trace(pts, k = 1, dash) { // draw the first share k of a line
  if (k <= 0) return null;
  const end = along(pts, k);
  ctx.beginPath();
  ctx.moveTo(...pts[0]);
  for (let i = 1; i < end.i; i++) ctx.lineTo(...pts[i]);
  ctx.lineTo(...end.at);
  ctx.setLineDash(dash ? dash.map((d) => d * px) : []);
  ctx.stroke();
  ctx.setLineDash([]);
  return end;
}
const dot = (x, y, r) => { ctx.beginPath(); ctx.arc(x, y, r, 0, TAU); ctx.fill(); };
function head({ at: [x, y], dir }, r = 3.4) {
  ctx.beginPath();
  for (const s of [2.55, -2.55]) { ctx.moveTo(x, y); ctx.lineTo(x + r * Math.cos(dir + s), y + r * Math.sin(dir + s)); }
  ctx.stroke();
}
function cross(x, y, r) { ctx.beginPath(); ctx.moveTo(x - r, y - r); ctx.lineTo(x + r, y + r); ctx.moveTo(x + r, y - r); ctx.lineTo(x - r, y + r); ctx.stroke(); }
function ball(x, y, r, turn = 0) {
  ctx.save(); ctx.translate(x, y); ctx.rotate(turn);
  ctx.fillStyle = orange; dot(0, 0, r); ctx.fillStyle = ink;
  weight(1.1); ctx.beginPath(); ctx.arc(0, 0, r, 0, TAU); ctx.moveTo(-r, 0); ctx.lineTo(r, 0); ctx.moveTo(0, -r); ctx.lineTo(0, r);
  ctx.moveTo(-r * 0.7, -r * 0.7); ctx.quadraticCurveTo(-r * 0.1, 0, -r * 0.7, r * 0.7); ctx.moveTo(r * 0.7, -r * 0.7); ctx.quadraticCurveTo(r * 0.1, 0, r * 0.7, r * 0.7);
  ctx.stroke(); ctx.restore(); weight();
}
function faded(k, fn) { if (k <= 0) return; const was = ctx.globalAlpha; ctx.globalAlpha = was * k; fn(); ctx.globalAlpha = was; }

// ---- plays, in feet from the baseline: x across the court, y out from under the rim. Real notation:
// a cut is a line, a pass is dashed, a dribble is a wave, a screen ends in a bar.
const RIM = [0, 5.25];
const PLAYS = [
  { // pick and roll: the big screens, the guard turns the corner, the big rolls to the rim
    five: [[0, 31], [-21, 19], [21, 21], [-22, 4], [10, 19]],
    moves: [[4, 1, 2, "screen", [[8, 25], [5, 28]]], [0, 2.3, 3.9, "dribble", [[9, 32], [13, 19]]], [4, 3.3, 4.8, "cut", [[1, 19], [2, 8]]]],
    ball: [[0, 4.8, 5.3, 4]], shot: 5.6,
  },
  { // give and go
    five: [[-2, 31], [-21, 17], [18, 20], [-22, 4], [7, 9]],
    moves: [[0, 1.8, 3.3, "cut", [[-6, 18], [-2, 7]]], [1, 2.2, 3.6, "cut", [[-16, 28], [-7, 29]]], [4, 1.6, 2.8, "cut", [[14, 6], [20, 5]]]],
    ball: [[0, 1, 1.6, 2], [2, 3.3, 3.9, 0]], shot: 4.2,
  },
  { // drive and kick, for the corner three
    five: [[5, 31], [-20, 20], [20, 19], [-8, 9], [9, 12]],
    moves: [[0, 1, 2.7, "dribble", [[12, 24], [4, 12]]], [2, 1.8, 3.2, "cut", [[24, 14], [22, 4.5]]], [1, 2.2, 3.6, "cut", [[-13, 29], [-3, 29]]]],
    ball: [[0, 3.4, 4, 2]], shot: 4.5,
  },
].map((play) => {
  const routes = play.moves.map(([who, a, b, kind, [via, to]]) => {
    let pts = arc(play.five[who], via, to);
    const run = pts;
    if (kind === "dribble") pts = Array.from({ length: 61 }, (_, i) => { const p = along(run, i / 60), w = i > 54 ? 0 : 0.9 * Math.sin(i * 0.95); return [p.at[0] - w * Math.sin(p.dir), p.at[1] + w * Math.cos(p.dir)]; });
    return { who, a, b, kind, run, pts };
  });
  const where = (i, t) => { const m = routes.find((r) => r.who === i); return !m ? play.five[i] : along(m.run, ease(between(t, m.a, m.b))).at; };
  return { ...play, routes, where };
});
const COURT = [
  [[-25, 0], [25, 0], [25, 42], [-25, 42], [-25, 0]], [[-8, 0], [-8, 19], [8, 19], [8, 0]], ring(0, 19, 6), ring(0, 42, 6, Math.PI, TAU),
  [[-22, 0], [-22, 9], ...ring(0, 5.25, 22.3, Math.PI - 0.17, 0.17), [22, 9], [22, 0]], [[-3, 4], [3, 4]],
];
const board = (n) => { const P = PLAYS[n]; return { every: 9.5, still: 0.52, draw(t) {
  ctx.scale(1.92, 1.92); ctx.translate(0, -21); px /= 1.92;
  weight(1.4); faded(0.55, () => { for (const l of COURT) trace(l); trace(ring(...RIM, 0.9)); });
  faded(between(t, 0, 0.7) * between(t, 9.5, 8.6), () => {
    weight(1.9);
    for (const r of P.routes) { // drawn just ahead of the player who runs it
      const end = trace(r.pts, ease(between(t, r.a - 0.7, r.a + 0.5)));
      if (!end || t < r.a + 0.4) continue;
      if (r.kind === "screen") trace([[end.at[0] - 2 * Math.sin(end.dir), end.at[1] + 2 * Math.cos(end.dir)], [end.at[0] + 2 * Math.sin(end.dir), end.at[1] - 2 * Math.cos(end.dir)]]); else head(end, 2);
    }
    let holder = 0, at = null;
    for (const [from, a, b, to] of P.ball) {
      const p = P.where(from, a), q = P.where(to, b);
      if (t > a - 0.3) { const end = trace([mix(p, q, 0.1), mix(p, q, 0.88)], between(t, a - 0.3, b), [5, 5]); if (t >= b) head(end, 1.8); }
      if (t >= a && t < b) at = mix(p, q, ease(between(t, a, b)));
      if (t >= b) holder = to;
    }
    P.five.forEach((_, i) => {
      const [x, y] = P.where(i, t), [gx, gy] = P.where(i, t - 0.35), off = i === holder || t < P.shot ? 0.2 : 0.26; // his man trails a step behind, between him and the rim
      trace(ring(x, y, 1.45, 0, TAU, 18)); cross(...mix([gx, gy], RIM, off + (dist([gx, gy], RIM) < 6 ? 0.55 : 0)), 1.1);
    });
    const from = P.where(holder, P.shot), fly = between(t, P.shot, P.shot + 0.95);
    if (fly >= 1) { const k = between(t, P.shot + 0.95, P.shot + 1.9); faded(1 - k, () => trace(ring(...RIM, 0.9 + 3.4 * k))); return; }
    const [bx, by] = fly > 0 ? mix(from, RIM, fly) : at || P.where(holder, t).map((v, i) => v + [1.7, 1.2][i]);
    ball(bx, by, 0.95 * (1 + 1.1 * Math.sin(Math.PI * fly)), t * 3);
  });
} }; };

// ---- the shooter's side of it: a jump shot, its arc and its angle
const NET = [30, -14], HAND = [-34, 14];
const jumper = { every: 6, still: 0.5, draw(t) {
  const path = arc(HAND, [2, -84], [NET[0], NET[1] - 1], 40), fly = between(t, 1.1, 2.7), out = between(t, 6, 5.3), swish = t > 2.7 ? Math.exp(-(t - 2.7) * 2.4) * Math.sin((t - 2.7) * 15) : 0;
  weight(); trace([[-48, 42], [48, 42]]); trace([[46, 42], [46, -24], [38, -24]]); weight(2.6); trace([[38, -34], [38, -12]]); trace([[23, NET[1]], [38, NET[1]]]); weight(1.3);
  for (const k of [0, 1, 2, 3]) trace(arc([23.6 + k * 4.2, NET[1]], [25 + k * 3.4 + swish * 3, NET[1] + 6], [26 + k * 2.6 + swish * 1.5, NET[1] + 12], 8));
  trace([[24.4, NET[1] + 5], [35.4, NET[1] + 5]]);
  weight(1.8); const lift = 4 * Math.sin(Math.PI * between(t, 0.7, 1.9)); // the shooter, up on his toes
  ctx.save(); ctx.translate(-38, -lift); trace(ring(0, 12, 3.6)); trace([[0, 16], [-1, 29], [-5, 41]]); trace([[-1, 29], [3, 35], [1, 41]]); trace([[-0.5, 19], [3, 20], [4, 14]]); ctx.restore();
  faded(out, () => {
    trace(path, fly, [4, 6]);
    faded(between(t, 1.4, 2), () => { weight(1.3); trace([HAND, [-14, 14]]); trace(ring(...HAND, 13, 0, -1.17, 12)); type("θ", -17, 6, 9); weight(); });
    const [x, y] = fly < 1 ? along(path, fly).at : [NET[0], NET[1] + 54 * between(t, 2.7, 3.4) ** 2];
    if (t < 3.4) ball(x, y - (fly ? 0 : lift), 4.2, -t * 5);
  });
} };

// ---- half brain, half network
const FOLDS = [
  [[-6, -34], [-15, -31], [-13, -23], [-23, -23], [-26, -30]], [[-5, -22], [-10, -15], [-19, -15], [-21, -9], [-31, -13]], [[-37, -6], [-29, -3], [-27, 4], [-35, 8]],
  [[-5, -9], [-13, -7], [-13, 1], [-20, 3], [-19, 11], [-27, 15]], [[-5, 5], [-10, 10], [-7, 17], [-15, 20], [-15, 28], [-23, 29]], [[-5, 25], [-9, 30], [-7, 36]], [[-31, 23], [-25, 21], [-22, 22]],
].map(smooth);
function smooth(p) { // through every point, no corners
  const out = [];
  for (let i = 0; i < p.length - 1; i++) for (let k = 0; k < 8; k++) {
    const [a, b, c, d] = [p[i - 1] || p[i], p[i], p[i + 1], p[i + 2] || p[i + 1]], u = k / 8;
    out.push([0, 1].map((j) => 0.5 * (2 * b[j] + (c[j] - a[j]) * u + (2 * a[j] - 5 * b[j] + 4 * c[j] - d[j]) * u * u + (3 * b[j] - a[j] - 3 * c[j] + d[j]) * u ** 3)));
  }
  return [...out, p.at(-1)];
}
const lobe = (side, bumps) => Array.from({ length: 121 }, (_, i) => { const k = i / 120, a = -Math.PI / 2 + side * Math.PI * k, r = 1 + (bumps ? 0.065 * Math.abs(Math.sin(k * Math.PI * 7)) : 0); return [side * 2.5 + 38 * r * Math.cos(a), 43 * r * Math.sin(a)]; });
const LEFT = lobe(-1, true), RIGHT = lobe(1, false);
const NODES = [[8, -34], [21, -29], [10, -20], [29, -17], [19, -11], [36, -4], [8, -5], [24, 2], [11, 9], [34, 13], [22, 17], [9, 23], [26, 29], [13, 36]];
const WIRES = NODES.flatMap((p, i) => NODES.map((q, j) => [i, j, dist(p, q)]).filter(([, j, d]) => j > i && d < 19.5));
const brain = { every: 8, still: 0.4, draw(t, T) {
  const beat = 1 + 0.012 * Math.sin(T * 1.6);
  ctx.scale(beat, beat); weight(2); trace(LEFT); trace([[-2.5, -43], [-2.5, 43]]); trace([[2.5, -43], [2.5, 43]]); faded(0.6, () => trace(RIGHT, 1, [3, 5]));
  weight(1.7); FOLDS.forEach((f, i) => { trace(f); const k = ((T * 0.22 + i * 0.37) % 1.6); if (k < 1) dot(...along(f, k).at, 1.5); });
  weight(1.2); faded(0.7, () => { for (const [i, j] of WIRES) trace([NODES[i], NODES[j]]); });
  WIRES.forEach(([i, j], n) => { const k = (T * 0.45 + noise(n) * 3) % 3; if (k < 1) dot(...mix(NODES[i], NODES[j], k), 1.2); });
  NODES.forEach(([x, y], i) => dot(x, y, 1.7 + 1.1 * Math.max(0, Math.sin(T * 1.3 + i * 2.4)) ** 6));
} };

// ---- the arithmetic behind the page, written out by hand. [top, bottom] is a fraction.
const free = () => (document.documentElement.dataset.sport === "nba" ? ".44" : ".475");
const type = (text, x, y, size) => { ctx.font = `italic ${size}px "STIX Two Text", Cambria, Georgia, "Times New Roman", serif`; ctx.fillText(text, x, y); return ctx.measureText(text).width; };
const width = (text, size) => { ctx.font = `italic ${size}px "STIX Two Text", Cambria, Georgia, "Times New Roman", serif`; return ctx.measureText(text).width; };
function equation(parts, y, size, k) {
  const wide = (q, s) => (Array.isArray(q) ? Math.max(width(q[0], s * 0.86), width(q[1], s * 0.86)) + 5 : width(q, s)), full = parts.reduce((s, q) => s + wide(q, size), 0);
  if (k <= 0) return;
  const fit = Math.min(1, 98 / full);
  ctx.save(); ctx.translate((-full * fit) / 2, y); ctx.scale(fit, fit);
  ctx.beginPath(); ctx.rect(-2, -30, (full + 4) * k, 60); ctx.clip();
  let x = 0;
  for (const q of parts) {
    const w = wide(q, size), s = size * 0.86;
    if (Array.isArray(q)) { type(q[0], x + (w - width(q[0], s)) / 2, -size * 0.22, s); type(q[1], x + (w - width(q[1], s)) / 2, size * 0.98, s); weight(1.3); trace([[x + 1.5, 0], [x + w - 1.5, 0]]); } else type(q, x, size * 0.32, size);
    x += w;
  }
  ctx.restore();
}
const page = (lines) => ({ every: 11, still: 0.6, draw(t) {
  faded(between(t, 11, 10), () => lines().forEach((l, i, all) => equation(l, (i - (all.length - 1) / 2) * 30, 11, ease(between(t, 0.4 + i * 1.7, 2.2 + i * 1.7)))));
} });
const efficiency = page(() => [["eFG% = ", ["FG + ½ · 3P", "FGA"]], [`poss = FGA − OR + TO + ${free()} · FTA`], ["rating = 100 · ", ["pts", "poss"]]]);
const chance = page(() => [["P(cover) = Φ(", ["gap", "σ"], ")"], ["110 ÷ 210 = 52.4%"], ["x̄ ± 1.96 · ", ["s", "√n"]]]);
const bayes = page(() => [["P(A | B) = ", ["P(B | A) · P(A)", "P(B)"]], ["ŷ = β₀ + β₁x + ε"], ["min Σ (y − ŷ)²"]]);

// ---- a bell curve filling up ball by ball, and a cloud of points finding its line
const BELL = Array.from({ length: 61 }, (_, i) => { const x = (i / 60) * 6.4 - 3.2; return [x * 14.5, 30 - 62 * Math.exp((-x * x) / 2)]; });
const DROPS = [0, 1, -1, 0, -1, 1, 0, 2, 0, -2, 1, -1, 0, 1, -1, 0, 2, -2, 1, 0, -1, 0].map((c, i, all) => [c, all.slice(0, i).filter((d) => d === c).length]);
const curve = { every: 12, still: 0.7, draw(t, T) {
  weight(); trace([[-48, 30], [48, 30]]);
  for (let i = -3; i <= 3; i++) trace([[i * 14.5, 30], [i * 14.5, 33]]);
  faded(between(t, 12, 11), () => {
    trace(BELL, ease(between(t, 0.2, 2.2)));
    DROPS.forEach(([c, n], i) => { const k = between(t, 1.6 + i * 0.3, 2.2 + i * 0.3); if (k > 0) { ctx.beginPath(); ctx.arc(c * 14.5, -46 + (26 - n * 7.4 + 46) * k * k, 3.3, 0, TAU); ctx.stroke(); } });
    const at = 20 + 9 * Math.sin(T * 0.5);
    faded(between(t, 2, 3), () => { trace([[at, 34], [at, -38]], 1, [4, 4]); weight(1); for (let x = at + 3; x < 46; x += 3.4) { const y = 30 - 62 * Math.exp(-((x / 14.5) ** 2) / 2); trace([[x, 30], [x, y]]); } type("σ", -34, 0, 11); });
  });
} };
const CLOUD = Array.from({ length: 17 }, (_, i) => { const x = -38 + i * 4.9; return [x, clamp(-x * 0.62 + (noise(i + 3) - 0.5) * 34, -38, 34)]; });
const scatter = { every: 10, still: 0.6, draw(t) {
  weight(); head(trace([[-46, 42], [-46, -44]])); head(trace([[-46, 42], [46, 42]]));
  faded(between(t, 10, 9), () => {
    CLOUD.forEach(([x, y], i) => { const k = ease(between(t, 0.3 + i * 0.12, 0.8 + i * 0.12)); if (k) dot(x, y, 1.9 * k); });
    const line = (x) => -x * 0.62;
    trace([[-42, line(-42)], [42, line(42)]], ease(between(t, 3, 4.6)));
    weight(1.1); faded(0.7, () => CLOUD.forEach(([x, y], i) => trace([[x, y], [x, line(x)]], between(t, 4.6 + i * 0.09, 5.1 + i * 0.09), [2.5, 3])));
  });
} };

const WINGS = [
  { side: "left", scenes: [board(0), chance, brain, jumper, efficiency, board(2), curve], drift: 1, pace: 0.16 },
  { side: "right", scenes: [efficiency, board(1), curve, bayes, scatter, jumper, brain], drift: -1, pace: 0.24 },
];
const LOOSE = ["x", "o", "→", "x", "Σ", "o", "+", "x", "√", "o", "π", "x", "Δ", "o"];

function paint(W, c, t, still, lean) {
  const w = c.offsetWidth, h = c.offsetHeight;
  if (!w || !h) return;
  if (c.width !== w || c.height !== h) { c.width = w; c.height = h; }
  ctx = c.getContext("2d");
  ctx.setTransform(1, 0, 0, 1, 0, 0);
  ctx.clearRect(0, 0, w, h);
  const css = getComputedStyle(c);
  ink = css.color; orange = css.fill;
  Object.assign(ctx, { strokeStyle: ink, fillStyle: ink, lineCap: "round", lineJoin: "round", globalAlpha: 1, textAlign: "left", textBaseline: "alphabetic" });
  const gap = Math.max(16, (innerWidth - 1320) / 2 + 16), size = clamp(gap * 0.88, 168, 310), step = size * 1.24;
  const flip = W.side === "right", mirror = (x) => (flip ? w - x : x), roll = still ? 0 : scrollY;
  // Far layer: loose X's, O's and symbols, slower and fainter.
  const deep = h + 160, far = roll * W.pace * 0.4 + t * 2.2 * W.drift;
  LOOSE.forEach((g, i) => {
    const x = mirror(noise(i + (flip ? 40 : 0)) * (gap + 30)) + lean[0] * 4, y = ((((i / LOOSE.length) * deep + noise(i + 9) * 60 - far) % deep) + deep) % deep - 80 + lean[1] * 4;
    ctx.save(); ctx.translate(x, y); ctx.rotate(Math.sin(t * 0.25 + i) * 0.3); px = 1; weight(1.6); ctx.globalAlpha = 0.5;
    if (g === "x") cross(0, 0, 6); else if (g === "o") trace(ring(0, 0, 7)); else if (g === "→") head(trace(arc([-13, 5], [0, -8], [13, 3], 12)), 6); else type(g, -7, 7, 21);
    ctx.restore();
  });
  // Near layer: the scenes, one under another without end; two columns on a very wide screen.
  const cols = gap > 590 ? 2 : 1;
  for (let col = 0; col < cols; col++) {
    const off = roll * W.pace + (still ? 0 : t * 5 * W.drift) - 74 + col * step * 3.5, sway = cols > 1 ? 0 : Math.max(0, gap - size) / 2;
    for (let n = Math.floor(off / step) - 1; n * step - off < h + step; n++) {
      const S = W.scenes[((n % W.scenes.length) + W.scenes.length) % W.scenes.length], y = n * step - off + size / 2;
      if (y < -step || y > h + step) continue;
      const x = mirror(Math.max(gap / cols / 2, size * 0.51) + (gap / cols) * col + sway * (n % 2 ? 0.7 : -0.7)) + lean[0] * 9;
      ctx.save(); ctx.translate(x, y + lean[1] * 9); ctx.scale(size / 100, size / 100); ctx.rotate(Math.sin(t * 0.16 + n * 1.9) * 0.03);
      px = 100 / size;
      weight();
      S.draw(still ? S.every * S.still : (t + noise(n + col * 7) * S.every) % S.every, t);
      ctx.restore();
    }
  }
}

export function backdrop() {
  const room = matchMedia(ROOM), quiet = matchMedia("(prefers-reduced-motion: reduce)");
  const wings = WINGS.map((W) => { const c = document.createElement("canvas"); c.className = "wing " + W.side; c.setAttribute("aria-hidden", "true"); document.body.prepend(c); return [W, c]; });
  const all = (t, still) => { for (const [W, c] of wings) paint(W, c, t, still, lean); };
  let aim = [0, 0], lean = [0, 0], t = 0, last = 0, moved = 0, busy = false;
  addEventListener("pointermove", (e) => { aim = [e.clientX / innerWidth - 0.5, e.clientY / innerHeight - 0.5]; }, { passive: true });
  addEventListener("scroll", () => { moved = performance.now(); }, { passive: true });
  const frame = (now) => {
    if (!room.matches || reduced()) { busy = false; still(); return; }
    // Nothing moves while a sheet or menu is over the page, so its blur isn't redone every frame.
    if (document.querySelector("dialog[open]")) { last = 0; setTimeout(() => requestAnimationFrame(frame), 250); return; }
    t += last ? Math.min(0.1, (now - last) / 1000) : 0;
    last = now;
    lean = lean.map((v, i) => v + (aim[i] - v) * 0.06);
    all(t, false);
    // 30 frames a second is plenty for a drift; the scroll gets every frame.
    if (now - moved < 250) requestAnimationFrame(frame); else setTimeout(() => requestAnimationFrame(frame), 24);
  };
  function still() { if (room.matches) all(0, true); }
  const start = () => { if (busy) return; if (!room.matches || reduced()) return still(); busy = true; last = 0; requestAnimationFrame(frame); };
  for (const q of [room, quiet, matchMedia("(prefers-color-scheme: dark)")]) q.addEventListener("change", start);
  addEventListener("resize", start);
  new MutationObserver(start).observe(document.documentElement, { attributeFilter: ["data-theme", "data-sport"] });
  start();
}
