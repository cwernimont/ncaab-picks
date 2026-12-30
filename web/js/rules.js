// Shadow rules as they appear outside the Scoreboard: a rule's display name, a link to its row
// there, and the paper book's summary for Today.
import { h, fmt, shortDate, tile, tone } from "./util.js";
import { outcome, phase, scoreOf } from "./score.js";
import { sparkline } from "./charts.js";
import { splitBar, verdict } from "./viz/sharp.js";

// What past seasons say about a rule (shadow.json `bar.history`): [label, meaning].
export const HISTORY = {
  held: ["History held", "Profitable over every replayed season together, and since it was found. It still has to win forward."],
  failed: ["Blocked by history", "Lost over every replayed season together, or over the seasons since it was found, so no forward record can promote it."],
  short: ["Short history", "Too few past seasons have this line, so the rule needs twice the forward bets."],
};
// How a rule stands against the closing line (shadow.json `bar.sharp`, quant/betting/shadow.py `sharpness`).
export const GRADES = {
  sharp: ["Sharp", "Its numbers beat the closing line by more than the book's cut, and luck is an unlikely reason."],
  leaning: ["Leaning sharp", "Worth more than the cut on average, but luck could still explain it."],
  short: ["Short of the cut", "The line moves its way, but by less than the book's cut."],
  against: ["Behind", "The line doesn't move its way."],
  few: ["Too few bets", "Not enough bets with a closing number to say anything."],
  na: ["Bets the close", "It bets the last number itself, so there is nothing later to beat."],
};
export const gradeChip = (r) => {
  const G = GRADES[r.bar?.sharp];
  return G ? h("span", { class: "grade-chip " + r.bar.sharp, title: G[1], text: G[0] }) : null;
};
export const seasonsRun = (r) => Object.values(r.replay?.by_season || {}).filter((s) => s.n).length;
export const historyChip = (r) => {
  const H = HISTORY[r.bar?.history];
  return H ? h("span", { class: "hist-chip " + r.bar.history, title: H[1], text: H[0] }) : null;
};

export const ruleHref = (id) => "#sharp?" + new URLSearchParams({ rule: id });

export function ruleName(D, id) {
  const r = (D.shadow?.rules || []).find((x) => x.id === id);
  return r?.name || id;
}

// "Rule: <name>" linking to that rule on the Scoreboard; null for EV-picker picks.
export function ruleTag(D, id) {
  if (!id) return null;
  return h("a", { class: "rule-tag", href: ruleHref(id), title: "This pick was made by a paper-tested rule. Open its record on the Scoreboard." },
    h("span", { class: "k", text: "Rule" }), ruleName(D, id));
}

// The same side of the same game is one bet however many rules made it: the first one posted speaks for them all.
export function distinct(picks) {
  const by = new Map();
  for (const p of picks) {
    const k = [p.date, p.game_id, p.market, p.side].join("|"), q = by.get(k);
    if (!q || (p.posted_at || "") < (q.posted_at || "")) by.set(k, p);
  }
  return [...by.values()];
}
// The card: the few bets one bankroll would follow (shadow.json `card`). Null where the desk has none yet.
export const hasCard = (D) => (D.shadow?.card?.rules || []).length > 0;
export const cardPicks = (D) => (hasCard(D) ? (D.shadow.picks || []).filter((p) => p.card) : null);

// Higher confidence: the opener bets we expect to beat the cut by a margin (shadow.json `confidence`), a record of their own
// from the day it started. Null until the desk publishes one.
export const confident = (D) => (D.shadow?.confidence ? (D.shadow.picks || []).filter((p) => p.confident) : null);
// What "still there" can't promise (lab/findings/2026-12-30-number-life.md).
export const PRICE_KEY = "Prices reach us through ESPN, up to about 15 minutes behind DraftKings, so check the number there first.";

export function confidenceWords(D) {
  const X = D.shadow.confidence, past = X.past?.all, both = X.past ? X.past.spread && X.past.total : false, cut = `${Math.round(X.cut * 100)}%`;
  return {
    X, past, rule: `${both ? "Bets" : "Totals"} we expect to return more than ${cut} after DraftKings' cut.`,
    how: `When DraftKings posts its first number, we predict where it will close. If that makes the bet worth more than ${cut} after the cut, it counts here, on paper. This record started at 0-0 on ${shortDate(X.since)}.${both ? "" : " Nothing has shown yet that it works in this league, so this is a test."} ${PRICE_KEY}`,
    look: past ? `Looking back at this season and last, ${(past.w + past.l).toLocaleString("en-US")} bets like these went ${past.w}-${past.l} and returned ${fmt.signed(past.roi * 100, 1)}% each. That is a look back at games we had studied before. The live record is the real test.`
      : "Nothing is proven here yet. There is no past record to show, only what comes next.",
  };
}

// The evaluator's verdicts (shadow.json `evaluator`, quant/betting/evaluator.py): [label, meaning]. Worded only here.
export const VERDICTS = {
  keep: ["Keep", "Very likely to pay after the book's cut."],
  watch: ["Watch", "Not enough either way."],
  drop: ["Drop", "Its own bets say it doesn't pay. It stops betting."],
  early: ["Too early", "Too few bets to judge."],
};
export const verdictChip = (v) => (v ? h("span", { class: "grade-chip v-" + v.verdict, title: VERDICTS[v.verdict]?.[1], text: VERDICTS[v.verdict]?.[0] || v.verdict }) : null);

// The paper book in numbers, defined once for every tab. A bet written long after its quote
// (`late`) counts toward nothing; an open bet is one still waiting for its result.
const GRADED = new Set(["W", "L", "P"]);
export function book(picks, today) {
  const counted = distinct(picks.filter((p) => !p.late && p.result !== "void")), graded = counted.filter((p) => GRADED.has(p.result));
  const n = (r) => graded.filter((p) => p.result === r).length, [w, l, p] = ["W", "L", "P"].map(n);
  const clvs = distinct(picks.filter((q) => !q.late && GRADED.has(q.result) && q.entry !== "close")).map((q) => q.clv).filter(Number.isFinite); // the same bets as shadow.py `desk_sharp`
  return {
    counted, graded, w, l, p, units: graded.reduce((a, q) => a + (q.profit || 0), 0), risked: w + l,
    record: graded.length ? `${w}-${l}${p ? "-" + p : ""}` : "—", late: picks.filter((q) => q.late).length,
    clv: clvs.length ? clvs.reduce((a, b) => a + b, 0) / clvs.length : null,
    open: counted.filter((q) => q.date >= today && !GRADED.has(q.result)),
  };
}
// The last slate before today with graded paper bets.
export function lastNight(D) {
  const B = book(D.shadow?.picks || [], D.meta.today), date = B.graded.map((p) => p.date).filter((d) => d < D.meta.today).sort().at(-1);
  return date ? { date, ...book((D.shadow.picks || []).filter((p) => p.date === date), D.meta.today) } : null;
}

// Where one bet stands: `at` is next, live, waiting (no score yet), off (called off, nothing at stake) or done, `o` its result, ours or the early one.
export function stand(p, g) {
  const sc = scoreOf(g), ph = phase(g), graded = GRADED.has(p.result), o = graded || p.result === "void" ? { tone: p.result } : sc?.final ? outcome(p, sc) : null;
  return { p, g, sc, ph, o, graded, at: o ? "done" : ph === "off" ? "off" : ph === "final" || ph === "waiting" ? "waiting" : ph === "live" ? "live" : "next" };
}

// Today's paper bets as they stand: `rows` with an early answer (`o`) where the game is over but
// the desk hasn't graded it yet. The tally is for watching; the record only moves on a grade.
export function tonight(D, picks = D.shadow?.picks || []) {
  const B = book(picks, D.meta.today), games = new Map(D.games.map((g) => [g.date + ":" + g.id, g]));
  const rows = [...B.graded.filter((p) => p.date === D.meta.today), ...B.open].map((p) => {
    return stand(p, games.get(p.date + ":" + p.game_id) || { id: p.game_id, tipoff: p.tipoff });
  });
  const n = (t) => rows.filter((r) => r.o?.tone === t).length, is = (...ks) => rows.filter((r) => ks.includes(r.at));
  const [w, l, x] = ["W", "L", "P"].map(n);
  return { rows, w, l, p: x, tally: `${w}-${l}${x ? "-" + x : ""}`, riding: is("live", "next"), waiting: is("waiting"), done: is("done"), early: rows.filter((r) => r.o && !r.graded) };
}

export function paperLine(D) {
  const mine = cardPicks(D);
  if (mine) return cardLine(D, mine);
  const B = book(D.shadow?.picks || [], D.meta.today), T = tonight(D), n = T.riding.length;
  const parts = [n ? `${n} paper bet${n === 1 ? "" : "s"} riding` : T.waiting.length ? `${T.waiting.length} paper bet${T.waiting.length === 1 ? "" : "s"} waiting on a final score` : T.early.length ? `Today's paper bets are in: ${T.tally}, not graded yet` : "No paper bets riding right now"];
  if (T.done.length && (n || T.waiting.length || !T.early.length)) parts.push(`${T.tally} so far today`);
  if (B.graded.length) parts.push(`${B.record} on the record, ${fmt.units(B.units)}`);
  const ready = (D.shadow?.readiness?.rules || []).map((r) => r.eta?.ready).filter(Boolean).sort()[0];
  return h("a", { class: "paper-line", href: "#paper" },
    h("span", { class: "num" }, parts.join(" · ")),
    ready ? h("small", { text: `Road to live picks: first rule reaches its bet counts ~${shortDate(ready)}` }) : null,
    h("b", { "aria-hidden": "true", text: "→" }));
}

// The card's record, beside its title.
export function cardTally(D) {
  const B = book(cardPicks(D) || [], D.meta.today);
  return B.graded.length ? h("p", { class: "tally" }, h("b", { text: B.record }), " ", h("b", { class: "tone-" + (tone(B.units) || "even"), text: fmt.units(B.units) })) : null;
}

// Today's line where the desk has a card: its bets and record first, the test book as the small print.
function cardLine(D, mine) {
  const B = book(mine, D.meta.today), T = tonight(D, mine), n = T.riding.length + T.waiting.length, max = D.shadow.card.per_day;
  const parts = [n ? `${n} bet${n === 1 ? "" : "s"} on the card` : "Nothing on the card right now", B.graded.length ? `${B.record}, ${fmt.units(B.units)}` : "no results yet"];
  if (T.done.length) parts.splice(1, 0, `${T.tally} so far today`);
  return h("a", { class: "paper-line", href: "#paper" },
    h("span", { class: "num" }, parts.join(" · ")),
    h("small", { text: `At most ${max} a day.` }),
    h("b", { "aria-hidden": "true", text: "→" }));
}

// How the whole test is going, at a glance: running units and bets against the closing number. Opens the Scoreboard.
export function pulse(D) {
  const X = D.shadow?.sharp?.all, all = book(D.shadow?.picks || [], D.meta.today);
  if (!all.graded.length) return null;
  const line = h("div", { class: "pulse-line" }), days = new Map();
  let run = 0;
  for (const p of [...all.graded].sort((a, b) => a.date.localeCompare(b.date))) { run += p.profit || 0; days.set(p.date, run); }
  const points = [...days].map(([d, y]) => ({ x: Date.parse(d + "T12:00:00Z"), y })), ys = [0, ...points.map((p) => p.y)];
  requestAnimationFrame(() => sparkline(line, { points, color: `var(--${run >= 0 ? "good" : "bad"})`, domain: [Math.min(...ys) - 1, Math.max(...ys) + 1], name: "test units", yFormat: (v) => fmt.units(v), xFormat: (v) => shortDate(new Date(v).toISOString().slice(0, 10)), height: 56 }));
  const V = verdict(X, D.shadow?.sharp?.min);
  const mine = confident(D), C = mine && book(mine, D.meta.today);
  return h("section", { class: "card pulse" + (mine ? " three" : "") },
    mine ? h("div", {}, h("small", { text: "Higher confidence" }), h("b", { class: "big" + (C.graded.length ? " tone-" + (tone(C.units) || "even") : ""), text: C.graded.length ? fmt.units(C.units) : "0-0" }), h("span", { class: "num", text: C.graded.length ? `${C.record} since ${shortDate(D.shadow.confidence.since)}` : `counting from ${shortDate(D.shadow.confidence.since)}${C.open.length ? `, ${C.open.length} still out` : ""}` })) : null,
    h("div", { class: "run" }, h("small", { text: "All test bets this season" }), h("b", { class: "big tone-" + (tone(run) || "even"), text: fmt.units(run) }), h("span", { class: "num", text: `${all.record}, ${fmt.pct(all.risked ? all.w / all.risked : null)} wins` }), line),
    X?.clv_n ? h("div", {}, h("small", { text: "Are we sharp?" }), h("b", { class: "big", text: V.answer }), h("span", { class: "num", text: `${fmt.signed(X.clv_mean, 2)} points a bet against the close` }), splitBar([X.beat, X.tied, X.behind], true)) : null,
    h("a", { class: "more-link", href: "#sharp" + (D.home ? "" : "?sport=" + D.sport.id), text: "Scoreboard" }));
}

// Real-money tabs while picks are paused: say so, and show the record that does exist.
export function pausedPanel(D, what) {
  const B = book(D.shadow?.picks || [], D.meta.today);
  return h("section", { class: "card paused" },
    h("div", {}, h("h3", { text: what }),
      h("p", { class: "muted", text: "Real-money picks are paused until a rule proves itself on paper. Every rule is betting pretend units at real prices meanwhile, and that record is live." })),
    h("div", { class: "tiles" },
      tile("Test record", B.record, B.risked ? fmt.pct(B.w / B.risked) + " wins, 52.4% breaks even" : "nothing graded yet"),
      tile("Test units", B.graded.length ? fmt.units(B.units) : "—", "flat one-unit stakes", tone(B.graded.length ? B.units : null)),
      tile("Closing-line value", B.clv == null ? "—" : fmt.signed(B.clv, 2) + " pts", "our number against the last one", tone(B.clv))),
    h("a", { class: "btn", href: "#paper", text: "See the test bets" }));
}
