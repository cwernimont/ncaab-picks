// The season, one night at a time: scrub to a day and watch each ball roll from where the model
// leaned to where the game landed. Under it, a bar per night: up when the lean was right on more
// than half the games, down when it wasn't.
import { h, s, longDate, segmented, shortDate, stage } from "../util.js";
import { finalScore } from "../comparison.js";
import { played } from "../score.js";
import { gapBoard, gapOf, landed } from "./gapboard.js";
import { both, miss, off, story } from "./recap.js";

const state = { market: "spread", day: null, sport: null };
const PACE = 3000; // ms a night stays up while playing

export function replay(D, open) {
  const games = D.games.map(played).filter((g) => finalScore(g.result));
  if (state.sport !== D.sport.id) Object.assign(state, { sport: D.sport.id, day: null });
  const board = h("div", { class: "board" }), head = h("h3"), said = h("p", { class: "sub" }), segs = h("div", { class: "filters", style: "margin:0" }), strip = h("div", { class: "nights" }), pins = h("div", { class: "stories pins" });
  const range = h("input", { type: "range", min: 0, step: 1, "aria-label": "Night" }), play = h("button", { type: "button", class: "btn play" }), tally = h("p", { class: "sub tally" });
  let days = [], timer = 0, moved = false; // moved: the reader has picked a night, so Play goes on from it
  const by = new Map();
  const collect = () => {
    by.clear();
    for (const g of games) if (gapOf(g, state.market) != null && landed(g, state.market) != null) by.set(g.date, [...(by.get(g.date) || []), g]);
    days = [...by.keys()].sort();
  };
  const called = (gs) => { const v = gs.map((g) => gapOf(g, state.market) * landed(g, state.market)).filter(Boolean); return { n: v.length, right: v.filter((x) => x > 0).length }; };
  const stop = () => { clearInterval(timer); timer = 0; play.textContent = "Play the season"; };
  const at = () => Math.max(0, days.indexOf(state.day));

  const show = (still = false) => {
    const gs = by.get(state.day) || [], c = called(gs);
    head.textContent = longDate(state.day);
    said.textContent = `${gs.length} game${gs.length === 1 ? "" : "s"}, each rolling from our lean to the final, measured against the same line. Green means our lean was right, red means it was wrong: ${c.right} right of ${c.n}.`;
    range.max = days.length - 1;
    range.value = at();
    range.setAttribute("aria-valuetext", longDate(state.day));
    strip.querySelectorAll("rect").forEach((r) => r.classList.toggle("on", r.dataset.day === state.day));
    gapBoard(board, gs, state.market, { D, open, result: true, still });
    const told = gs.filter((g) => Number.isFinite(g.proj?.home_pts) && Number.isFinite(g.proj?.away_pts)).sort((a, b) => miss(a) - miss(b));
    pins.replaceChildren(...(told.length > 1 ? [story(D, "Best call that night", told[0], off(told[0]), both(told[0])), story(D, "Worst miss that night", told.at(-1), off(told.at(-1)), both(told.at(-1)))] : []));
  };
  // A bar reaches full height when three in four leans were right, or wrong.
  const drawStrip = () => {
    const all = called([...by.values()].flat()), W = strip.clientWidth || 900, H = 54, pad = 8, gap = (W - 2 * pad) / Math.max(1, days.length - 1), w = Math.max(1.5, Math.min(26, gap - 2)), x = (i) => (days.length > 1 ? pad + i * gap : W - pad);
    tally.textContent = `${days.length} night${days.length === 1 ? "" : "s"} so far, a bar each, up when we did better than a coin. Our lean was right on ${all.right} of ${all.n} games (${Math.round((100 * all.right) / (all.n || 1))}%). A coin gets 50%, and beating DraftKings' price takes 52.4%.`;
    strip.replaceChildren(s("svg", { viewBox: `0 0 ${W} ${H}`, width: "100%", height: H, "aria-hidden": "true" },
      s("line", { x1: 0, x2: W, y1: H / 2, y2: H / 2 }),
      days.map((d, i) => { const c = called(by.get(d)), v = c.n ? c.right / c.n - 0.5 : 0, t = Math.max(3, Math.min(1, Math.abs(v) / 0.25) * (H / 2 - 2)); return s("rect", { class: v >= 0 ? "up" : "down", "data-day": d, x: Math.max(0, Math.min(W - w, x(i) - w / 2)), width: w, y: v >= 0 ? H / 2 - t : H / 2, height: t, rx: 2 }, s("title", { text: `${shortDate(d)}: ${c.right} of ${c.n}` })); })));
  };
  const jump = (i, still) => { state.day = days[Math.max(0, Math.min(days.length - 1, i))]; show(still); };
  range.addEventListener("input", () => { stop(); moved = true; jump(Number(range.value), true); });
  range.addEventListener("change", () => jump(Number(range.value), false));
  strip.addEventListener("click", (e) => { const d = e.target.dataset?.day; if (d) { stop(); moved = true; state.day = d; show(); } });
  play.addEventListener("click", () => {
    if (timer) return stop();
    play.textContent = "Pause";
    jump(!moved || at() >= days.length - 1 ? 0 : at() + 1);
    moved = true;
    timer = setInterval(() => { if (!board.isConnected) return stop(); if (at() >= days.length - 1) return stop(); jump(at() + 1); }, PACE);
  });
  const start = () => {
    collect();
    segs.replaceChildren(segmented([["spread", "Spreads"], ["total", "Totals"]], state.market, (v) => { state.market = v; stop(); start(); }));
    if (!days.length) { head.textContent = "No finals yet"; said.textContent = "Each night with a line and a final score becomes a stop on this ride."; board.replaceChildren(); return; }
    if (!by.has(state.day)) state.day = days.filter((d) => d < D.meta.today || by.get(d).length >= 5).at(-1) || days.at(-1);
    drawStrip();
    show();
  };
  stop();
  const el = stage("Games", `Every ${D.sport.league} game the model has projected. Ride through the season, then dig into the table.`, null,
    h("div", { class: "board-head" }, h("div", {}, head, said), segs), board,
    h("div", { class: "ride" }, play, h("div", { class: "ride-track" }, strip, range)), tally, pins);
  requestAnimationFrame(start);
  return el;
}
