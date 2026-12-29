// Bets: the card, what you took, today's test bets and the latest results (site/data/shadow.json). How good
// any of it is belongs to the Scoreboard (sharp.js).
import { book, cardPicks, hasCard, ruleHref, tonight } from "../rules.js";
import { betList } from "../betlist.js";
import { myBets } from "../mine.js";
import { h, fmt, tone, card, empty, segmented, shortDate, stage, tipTime } from "../util.js";
import { showTip, hideTip } from "../charts.js";
import { reveal, turn } from "../motion.js";

const state = { market: "all" };
const STATUS_ORDER = { live: 0, candidate: 1, watch: 2, retired: 3 };
const GRADED = new Set(["W", "L", "P"]);

export function selection(p) {
  if (p.selection) return p.selection;
  const line = p.line == null ? "" : p.market === "total" ? " " + fmt.num(p.line, 1) : " " + fmt.line(p.line);
  if (p.market === "total") return (p.side === "under" ? "Under" : "Over") + line;
  const team = p.side === "home" ? p.home : p.side === "away" ? p.away : null;
  return (team || p.side || "—") + line;
}
// The last graded slate, one square per bet: filled won, hollow lost.
function lastSlate(graded, rulesById, today) {
  const days = graded.map((p) => p.date).sort(), day = days.filter((d) => d < today).at(-1) || days.at(-1); // today is still coming in
  if (!day) return null;
  const rows = graded.filter((p) => p.date === day).sort((a, b) => "WPL".indexOf(a.result) - "WPL".indexOf(b.result) || a.rule.localeCompare(b.rule));
  const n = (r) => rows.filter((p) => p.result === r).length, won = rows.reduce((a, p) => a + (p.profit || 0), 0);
  const games = new Set(rows.map((p) => p.game_id)).size;
  return card(`${shortDate(day)}, bet by bet`, `${n("W")}-${n("L")}${n("P") ? "-" + n("P") : ""} for ${fmt.units(won)} across ${rows.length} paper bet${rows.length === 1 ? "" : "s"} on ${games} game${games === 1 ? "" : "s"}.`,
    reveal(waffle(rows, rulesById, (p) => { location.hash = ruleHref(p.rule); })), h("div", { class: "legend" }, h("span", {}, h("i", { class: "sq W" }), "Won"), h("span", {}, h("i", { class: "sq L" }), "Lost"), n("P") ? h("span", {}, h("i", { class: "sq P" }), "Pushed") : null));
}

// One square per graded bet, readable on hover, focus or tap.
export function waffle(rows, rulesById, open) {
  return h("div", { class: "waffle" }, rows.map((p, i) => {
    const said = { W: "Won", L: "Lost", P: "Pushed" }[p.result];
    const tip = (e) => showTip(e.clientX ? e : (({ left, bottom }) => ({ clientX: left, clientY: bottom }))(e.target.getBoundingClientRect()), [{ value: `${selection(p)} ${fmt.price(p.price)}` }, { value: p.matchup },
      { value: said, label: fmt.units(p.profit) }, { value: rulesById[p.rule]?.name || p.rule }]);
    return h("button", { type: "button", class: p.result, style: `--i:${i}`, "aria-label": `${selection(p)}, ${p.matchup}: ${said}`, onpointermove: tip, onfocus: tip, onpointerleave: hideTip, onblur: hideTip,
      onclick: () => open(p) });
  }));
}

// How many bets are still out, or how today went once none are.
function outFact(D, picks) {
  const T = tonight(D, picks), out = T.riding.length + T.waiting.length;
  return !out && T.early.length ? ["today, not graded yet", T.tally] : ["bets still out", String(out)];
}

// Today's bets: a square each, turning over as its game ends. Early answers come from the live
// score and are marked so; the record above only moves when the desk grades.
const turned = new Set();
function todayCard(D, picks, rulesById, few) {
  const box = h("section", { class: "card", id: "riding" });
  let whole = false;
  const draw = () => {
    const T = tonight(D, picks), left = T.riding.length + T.waiting.length, order = { live: 0, waiting: 1, next: 2, done: 3 };
    const rank = (p) => STATUS_ORDER[rulesById[p.rule]?.status] ?? 9;
    const rows = T.rows.filter((r) => !r.graded).sort((a, b) => order[a.at] - order[b.at] || rank(a.p) - rank(b.p) || (a.p.tipoff || "").localeCompare(b.p.tipoff || ""));
    const place = (r) => (r.o ? "WLP".indexOf(r.o.tone) : 3), tiles = [...T.rows].sort((a, b) => place(a) - place(b)).map((r) => {
      const el = h("i", { class: r.o?.tone || "wait", title: `${selection(r.p)}, ${r.p.matchup || ""}` }), key = [r.p.date, r.p.game_id, r.p.rule, r.p.market].join();
      if (r.o && !turned.has(key)) { turned.add(key); turn(el, 200 + turned.size * 45); }
      return el;
    });
    box.replaceChildren(h("header", { class: "card-head" }, h("h3", { text: !T.rows.length ? "Riding now: 0" : T.done.length ? `Today: ${T.tally}${left ? `, ${left} still out` : ""}` : `Riding now: ${left}` }),
      h("p", { class: "muted", text: T.early.length ? "Each square turns over as its game ends. These results come from the live score. The record above moves when the desk grades them at its next update." : "Each bet turns over here when its game ends." + LIVE_KEY })),
    ...(T.rows.length ? [h("div", { class: "waffle now-riding", role: "img", "aria-label": `${T.w} won, ${T.l} lost, ${left} still out` }, tiles)] : []),
    rows.length ? betList(D, (whole ? rows : rows.slice(0, few)).map((r) => r.p), { rules: rulesById, dated: false, took: (p) => !hasCard(D) && ["candidate", "live"].includes(rulesById[p.rule]?.status) }) : empty("No paper bets riding. Rules only fire when their spot comes up."),
    ...(rows.length > few && !whole ? [h("button", { type: "button", class: "btn more", text: `Show all ${rows.length}`, onclick: () => { whole = true; draw(); } })] : []));
  };
  draw();
  const onScores = () => (box.isConnected ? draw() : document.removeEventListener("scores", onScores));
  document.addEventListener("scores", onScores);
  return box;
}

// The card: the few bets one bankroll would follow, apart from the book that tests every rule. The bets
// come first, then how they have done.
function theCard(D, rules, few) {
  const mine = cardPicks(D);
  if (!mine) return null;
  const max = D.shadow.card.per_day, box = h("section", { class: "card", id: "card", style: "margin-bottom:16px" });
  let whole = false;
  const draw = () => {
    const B = book(mine, D.meta.today), rows = [...B.open.sort((a, b) => (a.tipoff || "").localeCompare(b.tipoff || "")), ...[...B.graded].sort((a, b) => b.date.localeCompare(a.date))], n = Math.max(few, B.open.length);
    box.replaceChildren(h("header", { class: "card-head" }, h("h3", { text: "The card" }),
      h("p", { class: "muted", text: `What one bankroll would bet: only our strongest rules, only at the opener, at most ${max} a day. Still on paper until it proves itself. Prices checked ${tipTime(D.meta.generated)}.` })),
    rows.length ? betList(D, whole ? rows : rows.slice(0, n), { rules, took: () => true }) : empty("No bets yet. Most days have a few games these rules like, and some have none."),
    ...(rows.length > n && !whole ? [h("button", { type: "button", class: "btn more", text: `Show all ${rows.length}`, onclick: () => { whole = true; draw(); } })] : []),
    ...(B.graded.length ? [h("dl", { class: "facts card-facts" }, [["record", B.record], ["units, one a bet", fmt.units(B.units), tone(B.units)], ["closing-line value", B.clv == null ? "—" : fmt.signed(B.clv, 2) + " pts", tone(B.clv)]].map(([k, v, c]) => h("div", {}, h("dt", { text: k }), h("dd", { class: c ? "tone-" + c : "", text: v }))))] : []),
    h("p", { class: "small muted card-note", text: `${B.graded.length ? "" : "Nothing graded yet. "}One unit is 1% of your bankroll, so a $100 bet needs $10,000 behind it, and a day never risks more than ${max}%.${B.graded.length ? " " + BAR_KEY : ""}` }));
  };
  draw();
  const onScores = () => (box.isConnected ? draw() : document.removeEventListener("scores", onScores));
  document.addEventListener("scores", onScores);
  return box;
}

export default function render(root, D, params = {}) {
  const S = D.shadow || {}, rules = Object.fromEntries((S.rules || []).map((r) => [r.id, r])), few = innerWidth < 700 ? 4 : 6;
  if (!(S.rules || []).length && !(S.picks || []).length) return root.append(stage("Bets", "No paper bets yet. They show up here once the rules start betting."));
  const box = h("div");
  const draw = () => {
    const picks = (S.picks || []).filter((p) => state.market === "all" || p.market === state.market), B = book(picks, D.meta.today);
    const recent = picks.filter((p) => GRADED.has(p.result)).sort((a, b) => b.date.localeCompare(a.date) || (b.posted_at || "").localeCompare(a.posted_at || "")).slice(0, 24);
    const facts = () => [["test record", B.record], ["paper units", B.graded.length ? fmt.units(B.units) : "—", B.graded.length ? "tone-" + tone(B.units) : ""], outFact(D, picks)];
    const top = stage("Test bets", "Every rule bets pretend units at real DraftKings prices until one earns real money. This is the test, not a list to follow. A bet several rules made counts once.", facts(),
      h("div", { class: "filters", style: "margin:16px 0 0" }, segmented([["all", "All markets"], ["spread", "Spreads"], ["total", "Totals"]], state.market, (v) => { state.market = v; draw(); }), h("a", { class: "btn", href: "#sharp" + (D.home ? "" : "?sport=" + D.sport.id), text: "How good are they? Scoreboard" })));
    top.classList.add("plain", "second");
    const last = top.querySelector(".facts > :last-child"), recount = () => {
      if (!top.isConnected) return document.removeEventListener("scores", recount);
      const [label, value] = outFact(D, picks);
      last.replaceChildren(h("dt", { text: label }), h("dd", { text: value }));
    };
    document.addEventListener("scores", recount);
    box.replaceChildren(top, h("div", { class: "grid", id: "results", style: "grid-template-columns:minmax(0,1fr)" },
      todayCard(D, picks, rules, few), lastSlate(B.graded, rules, D.meta.today),
      h("div", { id: "graded" }, card("Recently graded", recent.length ? "Newest first. " + BAR_KEY : null, recent.length ? longList(D, recent, rules, few) : empty("Nothing graded yet. Results land in the hours after each game.")))));
  };
  const head = stage("Bets", null, null);
  head.classList.add("bare");
  root.append(head, ...[theCard(D, rules, few), myBets(D)].filter(Boolean), box);
  draw();
  if (params.see) setTimeout(() => document.getElementById(params.see)?.scrollIntoView({ block: "start" }), 60);
}

const BAR_KEY = "The bar is the final score and the tick is the number we bet. Green won, red lost.";
const LIVE_KEY = " While a game is on, its bar follows the live score.";

// A few at first, the rest on request.
function longList(D, picks, rules, n) {
  const box = h("div", {}, betList(D, picks.slice(0, n), { rules }));
  if (picks.length > n) box.append(h("button", { type: "button", class: "btn more", text: `Show all ${picks.length}`, onclick: () => box.replaceChildren(betList(D, picks, { rules })) }));
  return box;
}
