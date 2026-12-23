// Call it: a line of final margins, the road team's wins to the left and the home team's to the
// right. You drag the orange ball (a game that hasn't happened, for you) to your call. On the reveal
// the final drops onto the line, and you, our model and DraftKings each get a pin and how far off it was.
import { h, s, clear, fmt } from "../util.js";
import { drop, bump, reduced } from "../motion.js";

export const SPAN = 35; // fixed both ways, so the scale gives nothing away before the reveal
const SEAMS = "M0 -15.5V15.5M-15.5 0H15.5M-10.8 -10.8C-4.6 -4.8 -4.6 4.8 -10.8 10.8M10.8 -10.8C4.6 -4.8 4.6 4.8 10.8 10.8";
const pts = (x) => fmt.num(Math.abs(x)).replace(/\.0$/, "");

function ball(r, fill, seam = "#000") {
  return s("g", {}, s("circle", { r, fill }),
    s("path", { transform: `rotate(24) scale(${(r / 15.5).toFixed(3)})`, fill: "none", stroke: seam, "stroke-opacity": 0.3, "stroke-width": 1.5, d: SEAMS }));
}

// say(m): "PITT by 7.5" with the short names, "Tie" at zero.
export function sayMargin(m, [away, home]) {
  return m === 0 ? "Tie" : `${m > 0 ? home : away} by ${pts(m)}`;
}

// `short`: [away, home] abbreviations for the line; `names`: the full names, for screen readers.
export function callLine(el, { short, names, value = 0, onChange = () => {} }) {
  clear(el);
  const W = el.clientWidth || 800, small = W < 560, H = small ? 232 : 212, base = H - 44, rowH = small ? 40 : 28, R = small ? 13 : 15;
  const pad = R + 8, x = (m) => pad + ((Math.max(-SPAN, Math.min(SPAN, m)) + SPAN) / (2 * SPAN)) * (W - 2 * pad);
  const toM = (px) => ((px - pad) / (W - 2 * pad)) * 2 * SPAN - SPAN;
  const clamp = (m) => Math.max(-SPAN, Math.min(SPAN, Math.round(m * 2) / 2)) || 0;
  let v = clamp(value), locked = false;

  const svg = s("svg", {
    class: "chart callit-line", viewBox: `0 0 ${W} ${H}`, width: "100%", height: H, tabindex: 0, role: "slider",
    "aria-label": `Your call for the final margin, ${names[0]} at ${names[1]}`, "aria-valuemin": -SPAN, "aria-valuemax": SPAN,
  });
  // Each side of the tie washed in that team's Matchup color: blue away, orange home.
  svg.append(
    s("rect", { x: pad, y: base - 5, width: x(0) - pad, height: 10, rx: 5, fill: "var(--accent-wash)" }),
    s("rect", { x: x(0), y: base - 5, width: W - pad - x(0), height: 10, rx: 5, fill: "var(--orange-wash)" }),
    s("line", { class: "baseline", x1: pad, x2: W - pad, y1: base, y2: base }));
  const every = small ? 20 : 10;
  for (let m = -30; m <= 30; m += 10) {
    svg.append(s("line", { x1: x(m), x2: x(m), y1: base + 7, y2: base + (m === 0 ? 15 : 11), stroke: "var(--axis)" }));
    if (m % every === 0) svg.append(s("text", { x: x(m), y: base + 30, "text-anchor": "middle", text: m === 0 ? "Tie" : sayMargin(m, short) }));
  }
  const pins = s("g", { class: "callit-pins" }), finalG = s("g", { class: "callit-final" });
  const tag = s("text", { class: "callit-tag", y: base - R - 12, "text-anchor": "middle" });
  const mine = s("g", { class: "callit-ball" }, ball(R, "var(--ball)"));
  svg.append(pins, tag, mine, finalG);

  const place = () => {
    const at = x(v);
    mine.setAttribute("transform", `translate(${at.toFixed(1)} ${base})`);
    tag.setAttribute("x", Math.max(44, Math.min(W - 44, at)).toFixed(1));
    tag.textContent = sayMargin(v, short);
    svg.setAttribute("aria-valuenow", v);
    svg.setAttribute("aria-valuetext", sayMargin(v, names));
    onChange(v);
  };
  let held = false, before = v;
  const move = (e) => {
    const b = svg.getBoundingClientRect();
    v = clamp(toM(((e.clientX - b.left) / b.width) * W));
    place();
  };
  svg.addEventListener("pointerdown", (e) => { if (locked) return; held = true; before = v; svg.setPointerCapture(e.pointerId); move(e); });
  svg.addEventListener("pointermove", (e) => { if (held && !locked) move(e); });
  svg.addEventListener("pointerup", () => { held = false; });
  // The finger was scrolling the page, not dragging the ball: the call goes back to where it was.
  svg.addEventListener("pointercancel", () => { if (held && !locked) { v = before; place(); } held = false; });
  svg.addEventListener("keydown", (e) => {
    if (locked) return;
    const by = { ArrowLeft: -0.5, ArrowDown: -0.5, ArrowRight: 0.5, ArrowUp: 0.5, PageDown: -5, PageUp: 5 }[e.key];
    if (e.key === "Home" || e.key === "End") { e.preventDefault(); v = e.key === "Home" ? -SPAN : SPAN; place(); return; }
    if (!by) return;
    e.preventDefault();
    v = clamp(v + by);
    place();
  });
  place();
  el.append(h("div", { class: "callit-wrap" }, svg));

  // marks: [{who, at, shape: "ring" | "diamond" | "square", best}]. `still`: no motion (a redraw).
  function reveal(final, marks, still = false) {
    still ||= reduced();
    locked = true;
    held = false;
    svg.classList.add("locked");
    svg.setAttribute("aria-readonly", "true");
    tag.textContent = "";
    mine.style.display = "none";
    const fx = x(final), rows = [];
    const sorted = [...marks].sort((a, b) => Math.abs(a.at - final) - Math.abs(b.at - final));
    sorted.forEach((m, i) => {
      const mx = x(m.at), right = m.at >= final, off = Math.abs(m.at - final);
      const text = `${m.who} · ${sayMargin(Math.round(m.at * 10) / 10, short)} · ${off === 0 ? "dead on" : pts(off) + " off"}`, w = text.length * (small ? 6.4 : 7.2) + 14;
      // Wide: the label sits past the pin, away from the final, unless that would run off the edge, and
      // pins share a row when they fit. Narrow: each pin has its own row, its label above it, kept on screen.
      const outward = right ? mx + 10 + w < W : mx - 10 - w > 0;
      let lx = (right === outward) ? mx + 10 : mx - 10, anchor = (right === outward) ? "start" : "end", row;
      if (small) {
        anchor = "start";
        lx = Math.max(4, Math.min(W - 4 - w, Math.min(fx, mx)));
        rows.push([]);
        row = rows.length - 1;
      } else {
        const span = [Math.min(fx, mx, anchor === "start" ? lx : lx - w) - 4, Math.max(fx, mx, anchor === "start" ? lx + w : lx) + 4];
        row = rows.findIndex((r) => r.every(([a, b]) => span[1] < a || span[0] > b));
        if (row < 0) { rows.push([]); row = rows.length - 1; }
        rows[row].push(span);
      }
      const y = base - 34 - row * rowH, ty = small ? y - 10 : y + 4.5;
      const shape = m.shape === "ring" ? s("circle", { r: 6, fill: "var(--pane)", stroke: "var(--ink)", "stroke-width": 2.4 })
        : m.shape === "diamond" ? s("rect", { x: -5, y: -5, width: 10, height: 10, transform: "rotate(45)", fill: "var(--ink-2)" })
          : s("rect", { x: -5, y: -5, width: 10, height: 10, rx: 1.5, fill: "var(--axis)" });
      const g = s("g", { class: "callit-pin" + (m.best ? " best" : "") },
        s("line", { x1: fx, x2: mx, y1: y, y2: y, class: "miss" }),
        s("line", { x1: mx, x2: mx, y1: y, y2: base - 6, class: "drop" }),
        s("g", { transform: `translate(${mx.toFixed(1)} ${y})` }, shape),
        s("text", { x: lx, y: ty, "text-anchor": anchor, text: (m.at > SPAN || m.at < -SPAN ? "off the scale: " : "") + text }));
      pins.append(g);
      if (!still) g.animate?.([{ opacity: 0, transform: "translateY(6px)" }, { opacity: 1, transform: "none" }], { duration: 380, delay: 900 + i * 160, easing: "ease-out", fill: "backwards" });
    });
    const skin = ball(R, "var(--ink)", "var(--surface)"), topY = base - 34 - Math.max(0, rows.length - 1) * rowH - (small ? 26 : 16);
    const say = `Final: ${sayMargin(final, short)}`, half = say.length * (small ? 3.6 : 4.1) + 6;
    finalG.append(s("line", { x1: fx, x2: fx, y1: topY, y2: base, class: "final-bar" }),
      s("text", { class: "final-label", x: Math.max(half, Math.min(W - half, fx)).toFixed(1), y: topY - 8, "text-anchor": "middle", text: say }),
      s("g", { transform: `translate(${fx.toFixed(1)} ${base - R + 2})` }, skin));
    if (small) svg.append(pins); // narrow labels can cross the bar: they go on top, their halo clearing it
    if (!still) drop(skin, { height: base - R, delay: 150, keep: 0.32, bounces: 4 });
    svg.setAttribute("aria-valuetext", `Final: ${sayMargin(final, names)}. ` + sorted.map((m) => `${m.who} ${pts(Math.abs(m.at - final))} off`).join(", "));
    if (!still) setTimeout(() => bump(skin), 1100);
  }
  return { get value() { return v; }, reveal };
}
