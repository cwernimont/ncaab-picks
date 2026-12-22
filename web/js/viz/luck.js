// How good can pure luck look? A hundred pretend bettors flip coins; each ball is one bettor's
// win rate. With few bets plenty of them "beat" the book. Slide the bets up and luck runs out.
import { h, s, clear, segmented } from "../util.js";
import { drop } from "../motion.js";
import { settle } from "./gapboard.js";

const BETTORS = 100, BAR = 110 / 210;
const flips = (n) => { let w = 0; for (let i = 0; i < n; i++) w += Math.random() < 0.5; return w / n; };

export function luck() {
  const el = h("div", { class: "board" }), said = h("p", { class: "sub", role: "status" }), segs = h("div", { class: "filters", style: "margin:0" });
  let bets = 50;
  const run = () => {
    segs.replaceChildren(h("span", { class: "sub", text: "Bets each" }), segmented([25, 50, 100, 400, 1600].map((n) => [n, String(n)]), bets, (v) => { bets = v; run(); }),
      h("button", { type: "button", class: "btn", onclick: run, text: "Flip again" }));
    const rates = Array.from({ length: BETTORS }, () => flips(bets)), up = rates.filter((r) => r > BAR).length, best = Math.max(...rates);
    said.textContent = `${up} of 100 coin-flippers beat the 52.4% break-even over ${bets} bets, and the luckiest won ${Math.round(best * 100)}%. None of them knows anything.`;
    clear(el);
    const W = el.clientWidth || 900, small = W < 560, H = small ? 230 : 260, floor = H - 34, lo = 0.25, hi = 0.75, x = (v) => 20 + ((Math.max(lo, Math.min(hi, v)) - lo) / (hi - lo)) * (W - 40);
    let r = small ? 8 : 12, spots;
    // a coin's results land on a few exact spots, so spread each a hair to let the balls stack
    const xs = rates.map((v, i) => x(v) + (((i * 37) % 11) - 5) * 0.5);
    do { spots = settle(xs, r, W / 2); } while (Math.max(...spots.map((q) => q.y)) + r > floor - 8 && (r -= 0.5) > 2);
    const svg = s("svg", { class: "chart", viewBox: `0 0 ${W} ${H}`, width: "100%", height: H, role: "img", "aria-label": said.textContent },
      s("line", { class: "baseline", x1: 6, x2: W - 6, y1: floor, y2: floor }), s("line", { class: "refline", x1: x(BAR), x2: x(BAR), y1: 4, y2: floor }),
      [0.3, 0.4, 0.5, 0.6, 0.7].map((v) => s("text", { x: x(v), y: floor + 22, "text-anchor": "middle", text: `${Math.round(v * 100)}%` })),
      s("text", { x: x(BAR) + 7, y: 15, text: "break-even" }));
    spots.forEach((q, i) => {
      const skin = s("circle", { r: r - 0.6, fill: rates[i] > BAR ? "var(--series-2)" : "var(--ink-3)", "fill-opacity": rates[i] > BAR ? 1 : 0.6 });
      svg.append(s("g", { transform: `translate(${q.x.toFixed(1)} ${(floor - q.y).toFixed(1)})` }, skin));
      drop(skin, { height: floor - q.y + 20, delay: (i * 61) % 700 });
    });
    el.append(svg);
  };
  requestAnimationFrame(run);
  return h("section", { class: "stage plain" }, h("div", { class: "board-head" }, h("div", {}, h("h3", { text: "How good can pure luck look?" }), said), segs), el,
    h("p", { class: "sub", text: "This is why a hot month proves nothing, and why a rule here needs hundreds of paper bets before anyone believes it." }));
}
