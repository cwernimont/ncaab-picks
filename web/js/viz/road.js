// The road to live as a court: every rule a ball that starts at the far baseline and moves toward
// the rim as its graded paper bets build up. x is exact: the share of the bets it needs, taking
// whichever count is further behind. Lanes only keep the balls apart.
import { h, s, clear, fmt } from "../util.js";
import { reduced } from "../motion.js";

const need = (r, P) => ({ clv: r.entry === "close" ? 0 : r.bar?.clv_n ?? P.clv_n, roi: r.bar?.roi_n ?? P.roi_n });
export function progress(r, P) {
  const N = need(r, P), parts = [[r.n, N.roi], ...(N.clv ? [[r.clv_n, N.clv]] : [])];
  const [have, want] = parts.sort((a, b) => a[0] / a[1] - b[0] / b[1])[0];
  return { share: Math.min(1, have / want), have, want };
}

export function road(el, rows, { P, name, open }) {
  clear(el);
  if (!rows.length) return el.append(h("p", { class: "sub", text: "No candidate rules on the floor yet. One steps on when its record holds up." }));
  const W = el.clientWidth || 900, small = W < 620, lane = small ? 46 : 38, bed = Math.max(rows.length * lane, small ? 150 : 190), gap = (bed - rows.length * lane) / 2, top = 26, H = top + bed + 34, x0 = 16, rim = W - (small ? 34 : 78);
  const x = (v) => x0 + v * (rim - x0), mid = top + bed / 2;
  const svg = s("svg", { class: "chart road", viewBox: `0 0 ${W} ${H}`, width: "100%", height: H, role: "group", "aria-label": `${rows.length} candidate rules by the share of the paper bets each one needs` });
  // the floor: baselines, the three-point arc and the paint around the rim
  const floor = s("g", { class: "road-floor", "aria-hidden": "true" }), y1 = top - 6, y2 = H - 30, R = Math.min(W * 0.34, (y2 - y1) * 0.95), key = Math.min(38, (y2 - y1) * 0.26), paint = Math.min(W * 0.17, 150);
  floor.append(s("rect", { x: 4, y: y1, width: W - 8, height: y2 - y1, rx: 10 }),
    s("path", { d: `M${W - 4} ${mid - Math.min(R, (y2 - y1) / 2 - 8)}H${rim - R * 0.35}A${R} ${R} 0 0 0 ${rim - R * 0.35} ${mid + Math.min(R, (y2 - y1) / 2 - 8)}H${W - 4}` }),
    s("rect", { x: rim - paint, y: mid - key, width: W - 4 - rim + paint, height: key * 2 }), s("circle", { cx: rim - paint, cy: mid, r: key * 0.72 }),
    s("circle", { class: "rim", cx: rim + (small ? 11 : 32), cy: mid, r: small ? 8 : 12 }), s("line", { class: "glass", x1: rim + (small ? 24 : 52), x2: rim + (small ? 24 : 52), y1: mid - 26, y2: mid + 26 }));
  svg.append(floor);
  for (const v of small ? [0.25, 0.5, 1] : [0.25, 0.5, 0.75, 1]) svg.append(s("line", { class: "refline", x1: x(v), x2: x(v), y1, y2 }), s("text", { x: x(v), y: H - 10, "text-anchor": v === 1 ? "end" : "middle", text: v === 1 ? "all the bets it needs" : `${v * 100}%` }));
  svg.append(s("text", { x: 6, y: H - 10, text: "tip-off" }));
  rows.forEach((r, i) => {
    const p = progress(r, P), cy = top + gap + lane * (i + 0.5) + (small ? 8 : 0), cx = x(p.share), blocked = r.bar?.history === "failed", c = `var(--series-${r.market === "total" ? 2 : 1})`;
    const label = `${name(r)} · ${p.have} of ${p.want}`, right = small || cx + 24 + label.length * 7 < W - 8;
    const spin = s("path", { transform: "scale(.7)", fill: "none", stroke: "#000", "stroke-opacity": 0.4, "stroke-width": 1.5, d: "M0 -15.5V15.5M-15.5 0H15.5M-10.8 -10.8C-4.6 -4.8 -4.6 4.8 -10.8 10.8M10.8 -10.8C4.6 -4.8 4.6 4.8 10.8 10.8" });
    const turn = s("g", {}, spin), ball = s("g", { transform: `translate(${cx.toFixed(1)} ${cy})` },
      s("circle", { r: 11, fill: blocked ? "var(--surface)" : c, stroke: c, "stroke-width": blocked ? 2 : 0 }), blocked ? null : turn, r.bar?.clv || r.bar?.roi ? s("circle", { r: 14.5, class: "pick-ring" }) : null);
    const count = s("tspan", { class: "road-n", text: `${small ? "" : "  "}${p.have} of ${p.want}${blocked ? ", blocked by history" : ""}` });
    const g = s("g", { class: "road-lane" + (blocked ? " blocked" : ""), tabindex: 0, role: "button", "aria-label": `${label} bets${blocked ? ", blocked by its history" : ""}${r.n ? `, ${fmt.signed((r.roi || 0) * 100, 1)}% return` : ""}. Open its record.`,
      onclick: () => open(r), onkeydown: (e) => { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); open(r); } } },
      s("rect", { class: "hit", x: 4, y: cy - lane / 2 - (small ? 8 : 0), width: W - 8, height: lane, rx: 8 }),
      s("line", { class: "trail", x1: x0, x2: cx, y1: cy, y2: cy, stroke: c }), ball,
      s("text", { class: "road-name", x: small ? 12 : right ? cx + 19 : cx - 19, y: small ? cy - 16 : cy + 4.5, "text-anchor": right ? "start" : "end" }, clip(small ? name(r).replace(/ at the (DraftKings )?opener/, "") : name(r), small ? Math.floor((W - 44) / 6.9) : 80), small ? null : count), small ? s("text", { class: "road-name", x: cx + 19, y: cy + 4.5 }, count) : null);
    svg.append(g);
    if (!reduced() && ball.animate && p.share > 0) {
      const t = { duration: 900 + 900 * p.share, delay: 250 + i * 90, easing: "cubic-bezier(.3,.1,.2,1)", fill: "backwards" };
      ball.animate([{ transform: `translate(${x0}px, ${cy}px)` }, { transform: `translate(${cx}px, ${cy}px)` }], t);
      turn.animate([{ rotate: "0deg" }, { rotate: `${(((cx - x0) / 11) * 57.3).toFixed(0)}deg` }], { ...t, fill: "both" });
      g.querySelector(".trail").animate([{ transform: "scaleX(0)" }, { transform: "none" }], t);
    }
  });
  el.append(svg);
}
const clip = (t, n) => (t.length > n ? t.slice(0, n - 1).trimEnd() + "…" : t);
