// What the paper trader would bet in each game, for the Today tab: its ledger picks plus the bets
// its close-to-tip rules would make at the current line (shadow.json `picks` and `expected`).
// The card's bets speak first (candidate and live rules where the desk has no card). The rest are only heard where those have no side,
// and two rules of the same rank on opposite sides cancel, as they do when picks are real.
import { h, fmt } from "./util.js";
import { abbr } from "./crest.js";
import { gapOf, lineOf } from "./viz/gapboard.js";
import { tookButton } from "./mine.js";
import { hasCard, ruleName } from "./rules.js";
import { outcome, phase, scoreOf, standing } from "./score.js";
import { selection } from "./views/paper.js";

const num = Number.isFinite;
const FRONT = new Set(["candidate", "live"]);

// Points the model sits toward `side`, against the number that was bet.
function modelEdge(g, market, side, line) {
  const m = g?.model || {};
  if (market === "total") return num(m.total) && num(line) ? (side === "over" ? m.total - line : line - m.total) : null;
  return num(m.home_line) && num(line) ? line - (side === "home" ? m.home_line : -m.home_line) : null;
}
function currentLine(g, market, side) {
  const c = g ? lineOf(g) : {}, v = market === "total" ? c.total : c.home_spread;
  return num(v) ? (market === "spread" && side === "away" ? -v : v) : null;
}

const PRICE = { home: "home_price", away: "away_price", over: "over_price", under: "under_price" };

// A bet against the line now: the number, its price, and how many points worse than ours it is.
function against(g, p) {
  const now = currentLine(g, p.market, p.side);
  return { now, price: g ? lineOf(g)[PRICE[p.side]] : null, worse: now == null || p.line == null ? 0 : p.side === "over" ? now - p.line : p.line - now };
}
const gamesAhead = (D) => new Map([...(D.meta.preview || []), ...D.games].map((g) => [g.date + ":" + g.id, g]));

// Every game-market with a bet from today on: Map "date:game id" -> { spread, total }.
export function advice(D) {
  const games = gamesAhead(D);
  const front = new Set((D.shadow?.rules || []).filter((r) => FRONT.has(r.status)).map((r) => r.id));
  const by = new Map(), onCard = hasCard(D);
  for (const p of [...(D.shadow?.picks || []), ...(D.shadow?.expected || []).map((e) => ({ ...e, expected: true, result: "pending" }))]) {
    if (p.date < D.meta.today || p.result === "void") continue;
    const key = [p.date + ":" + p.game_id, p.market].join("|");
    if (!by.has(key)) by.set(key, []);
    by.get(key).push(p);
  }
  const out = new Map();
  for (const [key, all] of by) {
    const [id, market] = key.split("|"), g = games.get(id);
    const first = all.filter((p) => (onCard ? p.card : front.has(p.rule))), lead = first.length > 0, rows = lead ? first : all;
    const split = new Set(rows.map((p) => p.side)).size > 1;
    // one bet speaks for the side: a placed one before an expected one, an on-time one before a late one
    const p = [...rows].sort((a, b) => !!a.expected - !!b.expected || !!a.late - !!b.late)[0];
    const bet = { home: g?.home, away: g?.away, tipoff: g?.tipoff, ...p };
    const a = { market, side: p.side, lead, split, bet, g, rules: [...new Set(rows.map((q) => q.rule))], late: !!p.late, expected: !!p.expected,
      edge: modelEdge(g, market, p.side, p.line) ?? p.model_edge ?? null, ...against(g, p) };
    if (!out.has(id)) out.set(id, {});
    out.get(id)[market] = a;
  }
  return out;
}

// The bet to follow in each market of a game: a candidate rule's paper pick where there is one, else
// the side our number leans to. A lean is not a bet, and the page always says which it is.
// `main` is the one the home page shows: a paper pick first, then the bigger gap for its market.
const LEAN_MIN = 0.5; // closer than this and our number agrees with the line
export function betsOn(D, g, A = {}) {
  const c = lineOf(g), sigma = { spread: D.meta.params?.spread_sigma ?? 11, total: D.meta.params?.total_sigma ?? 15 };
  const one = (market) => {
    const base = market === "total" ? c.total : c.home_spread, gap = gapOf(g, market), a = A[market];
    if (!num(base)) return null;
    if (a?.lead && !a.split && num(a.bet.line)) return { market, side: a.side, line: a.bet.line, homeLine: a.side === "away" ? -a.bet.line : a.bet.line, price: a.bet.price, gap: a.edge ?? gap, paper: a, size: 9 };
    const side = gap == null || Math.abs(gap) < LEAN_MIN ? null : market === "total" ? (gap > 0 ? "over" : "under") : gap > 0 ? "home" : "away";
    return { market, side, line: side === "away" ? -base : base, homeLine: base, price: side ? c[PRICE[side]] : null, gap, paper: null, size: side ? Math.abs(gap) / sigma[market] : 0 };
  };
  const spread = one("spread"), total = one("total");
  return { spread, total, main: [spread, total].filter((b) => b?.side).sort((x, y) => y.size - x.size)[0] || null };
}
export const betText = (D, g, b) => (b.market === "total" ? `${b.side === "over" ? "Over" : "Under"} ${String(+b.line)}` : `${abbr(D, b.side === "home" ? g.home : g.away)} ${fmt.line(b.line)}`);

// What the lab found when it asked whether agreement matters (lab/findings/2026-12-22-agreement.md in each desk).
export const AGREEMENT = {
  ncaab: "Does the model agreeing matter? In college, rules that ignore the model won 52% with it on their side and 50% against it (2017 to 2023, at the close), then 55% and 51% since 2026. That is a real gap, but too thin at closing lines to bet on, so it doesn't rank these picks yet.",
  nba: "Does the model agreeing matter? Not in past NBA games: rules that ignore the model did no better with it on their side, so it doesn't rank these picks.",
};

// The same notes on their own, for the top of a matchup.
export const pickNotes = (D, g) => { const A = advice(D).get(g.date + ":" + g.id); return A ? adviceNotes(A, D).filter(Boolean) : []; };

const ruleText = (D, a) => (a.rules.length > 1 ? `${a.rules.length} ${a.lead ? "candidate" : "watch"} rules` : ruleName(D, a.rules[0]));
const modelText = (a) => (a.edge == null ? "No model number" : Math.abs(a.edge) < 0.05 ? "Model matches the line"
  : `Model ${a.edge > 0 ? "agrees" : "disagrees"} by ${fmt.num(Math.abs(a.edge))}`);
const show = (a, v) => (a.market === "total" ? fmt.num(v, 1) : fmt.line(v));

const gameOf = (a) => a.g || { id: a.bet.game_id, tipoff: a.bet.tipoff };
// Where a bet stands: "open" (the number can still be had), "moved" (it can't), "live", "final".
export function stageOf(a) {
  const ph = phase(gameOf(a));
  return ["W", "L", "P"].includes(a.bet.result) || ph === "final" ? "final" : ph !== "next" ? "live" : a.worse > 0 ? "moved" : "open";
}
// The result of a finished bet, from its grade or, until that lands in the morning, the final score.
function cameOut(a) {
  if (stageOf(a) !== "final") return null;
  const o = outcome(a.bet, scoreOf(gameOf(a))), done = a.bet.result;
  if (["W", "L", "P"].includes(done)) return { tone: done, text: o?.tone === done ? o.text : { W: "Won", L: "Lost", P: "Push" }[done], graded: true };
  return o && { ...o, graded: false };
}

// Can the number still be had? Once the game tips, how is it going?
export function numberText(a, D) {
  const at = stageOf(a);
  if (at === "final") { const o = cameOut(a); return !o ? "Awaiting the final" : o.graded ? `${{ W: "Won", L: "Lost", P: "Push" }[o.tone]} ${fmt.units(a.bet.profit)}` : "Not graded yet"; }
  if (at === "live") return standing(a.bet, scoreOf(gameOf(a)), D.sport.minutes) || "Under way";
  if (a.expected) return "Placed near tip if it holds";
  if (a.now == null) return "Placed";
  return a.worse > 0 ? `Number gone, now ${show(a, a.now)}` : a.worse < 0 ? `Better now at ${show(a, a.now)}` : `Still there${a.price == null ? "" : " at " + fmt.price(a.price)}`;
}

// For a list of bets: whether each one still to tip can be had now, or null.
export function stillThere(D) {
  const games = gamesAhead(D);
  return (p) => {
    const g = p.result === "pending" && !p.late ? games.get(p.date + ":" + p.game_id) : null, a = g && { market: p.market, side: p.side, bet: p, g, ...against(g, p) };
    return !a || a.now == null || !["open", "moved"].includes(stageOf(a)) ? null : { gone: a.worse > 0, text: numberText(a, D) };
  };
}

// 0 for a bet whose number can still be had, 1 for the rest: lists put the ones to act on first.
export function reach(D) {
  const there = stillThere(D);
  return (p) => (there(p)?.gone === false ? 0 : 1);
}

// The notes at the foot of a game card. Candidate picks are loud, watch rules share one quiet line.
export function adviceNotes(A, D) {
  const all = [A.spread, A.total].filter(Boolean), watch = all.filter((a) => !a.lead && !a.split);
  return [...all.filter((a) => a.lead).sort((a, b) => a.split - b.split).map((a) => note(a, D)),
    watch.length ? h("div", { class: "advice watch", title: watch.flatMap((a) => a.rules.map((r) => ruleName(D, r))).join("\n") },
      h("small", {}, "Test bets: ", h("b", { text: watch.map((a) => { const o = cameOut(a); return selection(a.bet) + (o ? ` (${o.text.toLowerCase()})` : a.expected ? " near tip" : ""); }).join(", ") }))) : null];
}
function note(a, D) {
  const names = a.rules.map((r) => ruleName(D, r)).join("\n");
  if (a.split) return h("div", { class: "advice split", title: names }, h("small", {}, h("b", { text: `No ${a.market} bet: ` }), "candidate rules disagree"));
  const o = cameOut(a);
  return h("div", { class: "advice lead", title: names },
    o ? h("span", { class: "stamp " + o.tone, text: o.text }) : null,
    h("div", { class: "advice-top" }, h("span", { class: "advice-tag", text: "Paper pick" }), h("b", { text: selection(a.bet) }), h("span", { class: "advice-price", text: fmt.price(a.bet.price) })),
    h("div", { class: "advice-facts" }, h("span", { text: modelText(a) }), h("span", { text: numberText(a, D) })),
    h("small", { text: ruleText(D, a) + (a.late ? " · recorded late, so it won't count" : "") }),
    a.expected ? null : tookButton(D, a.bet));
}
