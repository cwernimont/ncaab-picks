// The desk's shorthand in plain words. `term("clv")` is the word itself, tap to define it.
import { h } from "./util.js";

const TERMS = {
  clv: ["CLV", "Closing-line value", "How many points better our number was than the final one before tip. Bet +6 and it closes +4.5: that is +1.5. Beating the close again and again is the earliest sign of a real edge."],
  worth: ["What a move is worth", "What a move is worth", "If the last number before tip is fair, a bet's profit can be read from it: how much better our number was, minus DraftKings' cut of about 4.5%. A line can move our way and still not cover the cut."],
  roi: ["ROI", "Return on investment", "Profit divided by everything staked. At the usual -110 price a bet has to win 52.4% of the time just to reach zero."],
  replay: ["Replay", "Replay", "The rule run over past seasons, using the lines and prices of the time. Good for ruling ideas out, since a lucky pattern can look great on games already played."],
  holdout: ["Holdout", "Holdout", "Past seasons that were kept out of sight while the rule was being found, then used once to test it. Fairer than the full replay."],
  forward: ["Forward", "Forward record", "Paper bets made on games that hadn't been played yet. This is the record that decides."],
  veto: ["Veto", "Line-move veto", "A guard that skips a bet when the line has already moved against it. \"Veto kept\" is a rule's record without the bets it would have skipped."],
  opener: ["Opener", "Opener", "DraftKings' first number for a game, usually posted the evening before. It is softer than the closing line, so most of our rules aim for it."],
  interval: ["95% range", "95% range", "Where the true value probably sits, given how few bets we have. While the range still includes zero, luck could explain the whole result."],
  unit: ["Unit", "Unit", "One flat stake. Paper bets are always one unit, so +12u means twelve stakes ahead."],
  edge: ["Edge model", "Edge model", "Our own forecast of the score, built from box scores, schedule and luck-adjusted shooting. A gap is how far it sits from DraftKings' line."],
  bar: ["The bar", "The bar", "What a rule must show on paper before a person considers it for real money: enough bets, a closing-line record clearly worth more than DraftKings' cut, and a profit."],
};

let pop = null, from = null;
function close() { pop?.remove(); from?.setAttribute("aria-expanded", "false"); pop = from = null; }
document.addEventListener("pointerdown", (e) => { if (pop && !pop.contains(e.target) && !from.contains(e.target)) close(); }, true);
document.addEventListener("keydown", (e) => { if (e.key === "Escape" && pop) { const b = from; close(); b.focus(); } });
window.addEventListener("hashchange", close);
window.addEventListener("scroll", () => { if (pop && Math.abs(scrollY - pop._y) > 60) close(); }, { passive: true });

function open(btn, title, text) {
  const again = from === btn;
  close();
  if (again) return;
  from = btn;
  pop = h("div", { class: "term-pop", role: "status" }, h("b", { text: title }), h("p", { text }));
  pop._y = scrollY;
  document.body.append(pop);
  if (pop.showPopover) { pop.popover = "manual"; pop.showPopover(); }
  const r = btn.getBoundingClientRect(), w = pop.offsetWidth, ht = pop.offsetHeight;
  pop.style.left = Math.max(10, Math.min(innerWidth - w - 10, r.left + r.width / 2 - w / 2)) + "px";
  pop.style.top = (r.bottom + ht + 16 > innerHeight ? r.top - ht - 10 : r.bottom + 10) + "px";
  btn.setAttribute("aria-expanded", "true");
}
export function term(id, text) {
  return h("button", { type: "button", class: "term", "aria-expanded": "false", text: text || TERMS[id][0],
    onclick: (e) => { e.preventDefault(); e.stopPropagation(); open(e.currentTarget, TERMS[id][1], TERMS[id][2]); } });
}
// The small "i" beside a title: how to read what is under it, out of the way until asked for.
export const info = (title, text) => h("button", { type: "button", class: "info", "aria-expanded": "false", "aria-label": `About ${title}`, text: "i",
  onclick: (e) => { e.preventDefault(); e.stopPropagation(); open(e.currentTarget, title, text); } });
export const words = (...ids) => h("p", { class: "words" }, "New here? Tap a word: ", ids.map((id) => term(id)));
