// The team map: every team by offense (right is better) and defense (up is better). Flat, it is
// an exact scatter; each dot wears its team's color (the NBA's 30 wear full crests). Tilted, tempo becomes depth and the cloud can be turned by dragging.
import { clear, h, fmt } from "../util.js";
import { showTip, hideTip, niceTicks } from "../charts.js";
import { reduced } from "../motion.js";
import { bright, look } from "../crest.js";

export function teamMap(el, D, { onPick, conf = null, picked = null }) {
  clear(el);
  const canvas = h("canvas", { tabindex: 0, role: "img" }), ctx = canvas.getContext("2d");
  el.append(canvas);
  const T = D.teamNames.map((n) => D.teams[n]).filter((t) => [t.adjoe, t.adjde, t.adjt].every(Number.isFinite)).sort((a, b) => a.rank - b.rank);
  const W = el.clientWidth || 900, H = W < 560 ? 360 : 470, dpr = Math.min(2, window.devicePixelRatio || 1);
  canvas.width = W * dpr; canvas.height = H * dpr; canvas.style.height = H + "px";
  canvas.setAttribute("aria-label", `Map of ${T.length} teams by adjusted offense and defense. Arrow keys step through teams by power rank; the table below has every number.`);
  const ext = (k) => { const v = T.map((t) => t[k]), a = Math.min(...v), b = Math.max(...v), m = (b - a) * 0.05 || 1; return [a - m, b + m]; };
  const eo = ext("adjoe"), ed = ext("adjde"), et = ext("adjt");
  const unit = (v, [a, b]) => ((v - a) / (b - a)) * 2 - 1;
  const color = Object.fromEntries(["--ink", "--ink-2", "--ink-3", "--grid", "--series-1", "--series-2", "--surface"].map((k) => {
    // Canvas can't take light-dark(): read the resolved color off a probe inside the stage.
    const probe = h("i", { style: `color:var(${k})` }); el.append(probe);
    const c = getComputedStyle(probe).color; probe.remove(); return [k, c];
  }));
  const dark = +(/\d+/.exec(color["--ink"]) || [0])[0] > 128;
  const pts = T.map((t) => ({ t, x: unit(t.adjoe, eo), y: -unit(t.adjde, ed), z: unit(t.adjt, et), c: bright(D, t.team, dark), look: look(D, t.team), px: 0, py: 0, k: 1 }));
  const small = W < 560, font = `600 ${small ? 11 : 12.5}px Archivo, system-ui, sans-serif`;
  // The numbers up the side need room beside the sideways label: the NBA's are as wide as "112.5".
  ctx.font = font;
  const ox = Math.max(small ? 36 : 62, 26 + Math.max(...niceTicks(ed[0], ed[1], 5).map((v) => ctx.measureText(String(v)).width))), oy = 40, hw = (W - ox - 14) / 2, hh = (H - oy - 12) / 2, badges = T.length < 40, r0 = badges ? (small ? 11 : 15) : small ? 4 : 5.2;
  let only = null; // names the search has narrowed to
  let yaw = 0, pitch = 0, depth = 0, hot = null, born = reduced() ? -1e9 : performance.now(), frame = 0, anim = null, moved = 0;
  const project = (x, y, z) => {
    z *= depth;
    const x1 = x * Math.cos(yaw) + z * Math.sin(yaw), z1 = -x * Math.sin(yaw) + z * Math.cos(yaw);
    const y1 = y * Math.cos(pitch) + z1 * Math.sin(pitch), z2 = z1 * Math.cos(pitch) - y * Math.sin(pitch);
    const k = 1 / (1 + 0.22 * depth * z2), fit = 1 - 0.27 * depth;
    return [ox + hw + x1 * hw * k * fit, 12 + hh - y1 * hh * k * fit, k, z2];
  };
  const dim = (t) => (conf && t.conf !== conf) || (only && !only.has(t.team));
  const paint = () => {
    frame = 0;
    const now = performance.now(), age = (now - born) / 1000;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    ctx.clearRect(0, 0, W, H);
    ctx.font = font;
    const seg = (a, b, c, w = 1) => { ctx.strokeStyle = c; ctx.lineWidth = w; ctx.beginPath(); ctx.moveTo(...project(...a).slice(0, 2)); ctx.lineTo(...project(...b).slice(0, 2)); ctx.stroke(); };
    const text = (s, x, y, align = "center", c = color["--ink-2"]) => { ctx.fillStyle = c; ctx.textAlign = align; ctx.fillText(s, x, y); };
    const back = 1; // the offense/defense grid stands behind the cloud
    for (const v of niceTicks(eo[0], eo[1], small ? 4 : 7)) { const u = unit(v, eo); if (Math.abs(u) > 1) continue; seg([u, -1, back], [u, 1, back], color["--grid"]); if (depth < 0.05) text(String(v), project(u, -1, 0)[0], H - oy + 6); }
    for (const v of niceTicks(ed[0], ed[1], 5)) { const u = -unit(v, ed); if (Math.abs(u) > 1) continue; seg([-1, u, back], [1, u, back], color["--grid"]); if (depth < 0.05) text(String(v), ox - 7, project(-1, u, 0)[1] + 4, "right"); }
    if (depth > 0.05) {
      for (const [a, b] of [[[-1, -1, -1], [1, -1, -1]], [[-1, -1, -1], [-1, -1, 1]], [[1, -1, -1], [1, -1, 1]], [[-1, -1, 1], [1, -1, 1]]]) seg(a, b, color["--ink-3"]);
    } else {
      text("Adjusted offense, points per 100 →", ox + hw, H - 8);
      ctx.save(); ctx.translate(small ? 9 : 13, 12 + hh); ctx.rotate(-Math.PI / 2); text("Better defense →", 0, 0); ctx.restore();
    }
    for (const p of pts) { const q = project(p.x, p.y, p.z); [p.px, p.py, p.k, p.d] = q; }
    let busy = false;
    for (const p of [...pts].sort((a, b) => b.d - a.d)) {
      const mark = p.t.team === picked, grow = Math.max(0, Math.min(1, (age - (p.x + 1) * 0.35) / 0.5));
      if (grow < 1) busy = true;
      const r = r0 * p.k * (1 - (1 - grow) ** 3) + (mark ? 4 : p === hot ? 3 : 0);
      if (r <= 0) continue;
      const big = badges || ((mark || p === hot) && r > 0);
      ctx.globalAlpha = mark || p === hot ? 1 : dim(p.t) ? 0.1 : 0.9;
      const R = big && !badges ? r + 7 : r;
      ctx.beginPath(); ctx.arc(p.px, p.py, R, 0, 7); ctx.fillStyle = big ? p.look.color : p.c; ctx.fill();
      if (big) { ctx.strokeStyle = p.look.alt; ctx.lineWidth = R > 12 ? 2 : 1.5; ctx.stroke(); }
      if (big && R > 9) {
        ctx.save(); ctx.fillStyle = p.look.ink; ctx.textAlign = "center"; ctx.font = `800 ${(R * [0, 0.9, 0.9, 0.78, 0.62][Math.min(4, p.look.abbr.length)]).toFixed(1)}px Archivo, system-ui, sans-serif`;
        ctx.fillText(p.look.abbr, p.px, p.py + R * 0.28); ctx.restore();
      }
      if (big) { ctx.globalAlpha = 1; if (p === hot || mark) { ctx.strokeStyle = color["--ink"]; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(p.px, p.py, R + 3, 0, 7); ctx.stroke(); } continue; }
      ctx.globalAlpha *= 0.55; ctx.fillStyle = "#fff"; ctx.beginPath(); ctx.arc(p.px - r * 0.3, p.py - r * 0.34, r * 0.34, 0, 7); ctx.fill();
      ctx.globalAlpha = 1;
      if (p === hot || mark) { ctx.strokeStyle = color["--ink"]; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(p.px, p.py, r + 2, 0, 7); ctx.stroke(); }
    }
    // Name the best team, the picked one, and (on the NBA's 30) everyone who fits.
    const names = badges ? pts.filter((p) => p.t.team === picked) : only && only.size < 9 ? pts.filter((p) => !dim(p.t)) : pts.filter((p) => p.t.team === picked || (!dim(p.t) && p.t.rank <= (small ? 1 : 5)));
    const boxes = [];
    for (const p of names) {
      const w = ctx.measureText(short(p.t.team)).width, gap = p.t.team === picked ? r0 + (badges ? 12 : 17) : r0 + 5, by = p.py + 4;
      const free = (x) => x > ox && x + w < W - 4 && !boxes.some((b) => x < b[0] + b[2] + 4 && x + w + 4 > b[0] && Math.abs(by - b[1]) < 14) &&
        !(T.length < 40 && pts.some((q) => q !== p && q.px > x - r0 && q.px < x + w + r0 && Math.abs(q.py - p.py) < r0 + 5));
      const bx = [p.px + gap, p.px - gap - w].find(free);
      if (bx == null) continue;
      boxes.push([bx, by, w]);
      text(short(p.t.team), bx, by, "left", color["--ink"]);
    }
    if (depth > 0.05) {
      ctx.lineJoin = "round"; ctx.lineWidth = 5; ctx.strokeStyle = color["--surface"];
      for (const [s, ...at] of [["Better offense →", 0, -1.13, -1], ["Faster ↗", 1.1, -1.06, 0], ["Better defense ↑", -1, 1.1, 1]]) {
        const [px, py] = project(...at), w = ctx.measureText(s).width / 2, tx = Math.max(w + 6, Math.min(W - w - 6, px)), ty = Math.max(14, Math.min(H - 6, py));
        ctx.textAlign = "center"; ctx.strokeText(s, tx, ty); text(s, tx, ty);
      }
    }
    if (busy || anim) queue();
  };
  const short = (n) => (T.length < 40 ? n.split(" ").slice(n.startsWith("Portland") ? 1 : -1).join(" ") : n);
  const queue = () => { if (!frame && el.isConnected) frame = requestAnimationFrame(() => { anim?.(); paint(); }); };
  const to = (ty, tp, td) => {
    const f = [yaw, pitch, depth], t0 = performance.now(), ms = reduced() ? 1 : 1000;
    anim = () => { const k = Math.min(1, (performance.now() - t0) / ms), e = 1 - (1 - k) ** 4; yaw = f[0] + (ty - f[0]) * e; pitch = f[1] + (tp - f[1]) * e; depth = f[2] + (td - f[2]) * e; if (k === 1) anim = null; };
    queue();
  };
  const find = (e) => {
    const b = canvas.getBoundingClientRect(), mx = e.clientX - b.left, my = e.clientY - b.top;
    let best = null, bd = 18 ** 2;
    for (const p of pts) { const d = (p.px - mx) ** 2 + (p.py - my) ** 2; if (d < bd && !dim(p.t)) { bd = d; best = p; } }
    return best;
  };
  const tell = (p, e) => { hot = p; queue(); if (!p) return hideTip(); showTip(e, [{ value: `#${p.t.rank} ${p.t.team}` }, { value: `${p.t.record}`, label: p.t.conf }, { value: fmt.num(p.t.adjoe), label: "offense" }, { value: fmt.num(p.t.adjde), label: "defense" }, { value: fmt.num(p.t.adjt), label: "tempo" }]); };
  let held = null;
  canvas.addEventListener("pointerdown", (e) => { held = [e.clientX, e.clientY, yaw, pitch]; moved = 0; });
  canvas.addEventListener("pointermove", (e) => {
    if (held && e.buttons && depth > 0.5) {
      moved = Math.max(moved, Math.hypot(e.clientX - held[0], e.clientY - held[1]));
      if (moved > 5) { if (!canvas.hasPointerCapture(e.pointerId)) canvas.setPointerCapture(e.pointerId); anim = null; hideTip(); yaw = held[2] + (e.clientX - held[0]) * 0.006; pitch = Math.max(-0.2, Math.min(1.2, held[3] + (e.clientY - held[1]) * 0.006)); queue(); return; }
    }
    const p = find(e); canvas.classList.toggle("hot", !!p); tell(p, e);
  });
  canvas.addEventListener("pointerup", () => { held = null; });
  canvas.addEventListener("pointerleave", (e) => { if (e.pointerType !== "touch") tell(null); });
  canvas.addEventListener("click", (e) => { const p = moved > 5 ? null : find(e); if (p) { hideTip(); onPick(p.t.team); } });
  let step = -1;
  canvas.addEventListener("keydown", (e) => {
    const list = pts.filter((p) => !dim(p.t));
    if (e.key === "Enter" && hot) return onPick(hot.t.team);
    if (!["ArrowRight", "ArrowLeft"].includes(e.key) || !list.length) return;
    e.preventDefault(); step = Math.max(0, Math.min(list.length - 1, step + (e.key === "ArrowRight" ? 1 : -1)));
    const b = canvas.getBoundingClientRect(), p = list[step]; tell(p, { clientX: b.left + p.px, clientY: b.top + p.py });
  });
  queue();
  document.fonts?.ready.then(queue);
  return {
    tilt: (on) => (on ? to(-0.5, 0.36, 1) : to(0, 0, 0)),
    pick: (team) => { picked = team; queue(); }, conf: (c) => { conf = c; queue(); }, find: (set) => { only = set; queue(); },
  };
}
