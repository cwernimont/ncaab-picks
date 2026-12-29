// Shadow rules as they appear outside the Paper trades tab: a rule's display name, a link
// to its row there, and the paper book's one-line summary for Today.
import { h, fmt, shortDate, tile, tone } from "./util.js";
import { outcome, phase, scoreOf } from "./score.js";

// What past seasons say about a rule (shadow.json `bar.history`): [label, meaning].
export const HISTORY = {
  held: ["History held", "Profitable over every replayed season together, and since it was found. It still has to win forward."],
  failed: ["Blocked by history", "Lost over every replayed season together, or over the seasons since it was found, so no forward record can promote it."],
  short: ["Short history", "Too few past seasons have this line, so the rule needs twice the forward bets."],
};
export const seasonsRun = (r) => Object.values(r.replay?.by_season || {}).filter((s) => s.n).length;
export const historyChip = (r) => {
  const H = HISTORY[r.bar?.history];
  return H ? h("span", { class: "hist-chip " + r.bar.history, title: H[1], text: H[0] }) : null;
};

export const ruleHref = (id) => "#paper?" + new URLSearchParams({ rule: id });

export function ruleName(D, id) {
  const r = (D.shadow?.rules || []).find((x) => x.id === id);
  return r?.name || id;
}

// "Rule: <name>" linking to that rule in Paper trades; null for EV-picker picks.
export function ruleTag(D, id) {
  if (!id) return null;
  return h("a", { class: "rule-tag", href: ruleHref(id), title: "This pick was made by a paper-tested rule. Open its record in Paper trades." },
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

// The paper book in numbers, defined once for every tab. A bet written long after its quote
// (`late`) counts toward nothing; an open bet is one still waiting for its result.
const GRADED = new Set(["W", "L", "P"]);
export function book(picks, today) {
  const counted = distinct(picks.filter((p) => !p.late && p.result !== "void")), graded = counted.filter((p) => GRADED.has(p.result));
  const n = (r) => graded.filter((p) => p.result === r).length, [w, l, p] = ["W", "L", "P"].map(n);
  const clvs = counted.map((q) => q.clv).filter(Number.isFinite);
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

// Where one bet stands: `at` is next, live, waiting (no score yet) or done, `o` its result, ours or the early one.
export function stand(p, g) {
  const sc = scoreOf(g), ph = phase(g), graded = GRADED.has(p.result), o = graded || p.result === "void" ? { tone: p.result } : sc?.final ? outcome(p, sc) : null;
  return { p, g, sc, ph, o, graded, at: o ? "done" : ph === "final" || ph === "waiting" ? "waiting" : ph === "live" ? "live" : "next" };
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

// Today's line where the desk has a card: its bets and record first, the test book as the small print.
function cardLine(D, mine) {
  const B = book(mine, D.meta.today), T = tonight(D, mine), all = book(D.shadow.picks || [], D.meta.today), n = T.riding.length + T.waiting.length, max = D.shadow.card.per_day;
  const parts = [n ? `${n} bet${n === 1 ? "" : "s"} on the card` : "Nothing on the card right now", B.graded.length ? `${B.record}, ${fmt.units(B.units)}` : "no results yet"];
  if (T.done.length) parts.splice(1, 0, `${T.tally} so far today`);
  return h("a", { class: "paper-line", href: "#paper" },
    h("span", { class: "num" }, parts.join(" · ")),
    h("small", { text: `At most ${max} a day. Testing every rule on the side: ${all.record}${all.graded.length ? `, ${fmt.units(all.units)}` : ""}` }),
    h("b", { "aria-hidden": "true", text: "→" }));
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
    h("a", { class: "btn", href: "#paper", text: "See the paper trades" }));
}
