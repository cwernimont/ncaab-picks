import { comparison, pickRows } from "../comparison.js";
import { atFirst, h, fmt, tile, tone, summarize, card, empty, tipTime, shortDate, longDate, segmented, payout, stage, court } from "../util.js";
import { info } from "../terms.js";
import { PRICE_KEY, book, cardPicks, confidenceWords, confident, hasCard, cardTally, ruleName, ruleTag, paperLine, pulse, tonight } from "../rules.js";
import { betList } from "../betlist.js";
import { reach, advice, AGREEMENT, betsOn, betText, numberText, stageOf } from "../advice.js";
import { abbr, crest } from "../crest.js";
import { bump, flip, turn } from "../motion.js";
import { margin, outcome, phase, scoreOf, scoresAt, standing } from "../score.js";
import { preview, previewing } from "../preview.js";
import { gapBoard, gapOf, landed, lineOf } from "../viz/gapboard.js";
import { recap, lastFinals, nightName } from "../viz/recap.js";
import { selection } from "./paper.js";
import { withOurs } from "./matchup.js";
import { following, yours } from "../following.js";

// Squares or a one-line list, remembered on this device.
function saved() { try { return localStorage.getItem("quant.games") === "list" ? "list" : "squares"; } catch { return "squares"; } }
const state = { slate: "lined", q: "", board: null, mode: "gap", whole: false, finals: null, sport: null, look: saved(), tests: false, sure: false, turned: new Set(), early: new Set() };
// How many games of a group to show at first.
const page = () => (innerWidth < 700 ? 12 : 24);

function numberLine(model, market, isTotal) {
  // Bettor-perspective lines: model fair line vs market line, the gap is the edge.
  const lo = Math.min(model, market) - 3, hi = Math.max(model, market) + 3;
  const pos = (v) => ((v - lo) / (hi - lo)) * 100;
  const f = isTotal ? (v) => v.toFixed(1) : (v) => fmt.line(Math.round(v * 2) / 2 === v ? v : +v.toFixed(1));
  return h("div", {},
    h("div", { class: "viz-label" }, h("span", { text: "Model vs market" }), h("b", { text: `${fmt.num(Math.abs(model - market))} pt gap` })),
    h("div", { class: "numline" },
      h("div", { class: "rail" }),
      h("div", { class: "seg-fill", style: `left:${Math.min(pos(model), pos(market))}%;width:${Math.abs(pos(model) - pos(market))}%` }),
      h("div", { class: "mk market", style: `left:${pos(market)}%`, title: "Market" }),
      h("div", { class: "mk model", style: `left:${pos(model)}%`, title: "Model" }),
      h("div", { class: "lab", style: `left:${pos(market)}%`, text: "Mkt " + f(market) }),
      h("div", { class: "lab", style: `left:${pos(model)}%;top:28px`, text: "Model " + f(model) })));
}

function probTrack(prob, price) {
  const be = 1 / (1 + payout(price));
  const lo = 0.4, hi = 0.7;
  const pos = (v) => Math.max(0, Math.min(100, ((v - lo) / (hi - lo)) * 100));
  return h("div", {},
    h("div", { class: "viz-label" }, h("span", { text: `Win probability vs ${fmt.pct(be)} break-even` }), h("b", { text: fmt.pct(prob) })),
    h("div", { class: "track" },
      h("div", { class: "fill", style: `width:${pos(prob)}%` }),
      h("div", { class: "tick", style: `left:${pos(be)}%`, title: "Breakeven" })));
}

export function pickCard(p, game, D) {
  const isTotal = p.market === "total";
  const open = game && game.open ? (isTotal ? game.open.total : game.open.home_spread) : null;
  const openSide = open == null ? null : isTotal ? open : p.side === "home" ? open : -open;
  const home = game ? game.home : p.home, away = game ? game.away : p.away;
  return h("article", { class: "pick" },
    h("div", { class: "pick-top" },
      h("div", { class: "pick-meta" },
        h("span", { class: "chip " + p.market, text: p.market }),
        h("span", { text: tipTime(p.tipoff) + (p.neutral ? " · neutral" : "") })),
      h("div", { class: "pick-sel" }, p.selection, h("small", { text: fmt.price(p.price) + " " + p.book })),
      h("div", { class: "pick-game", text: `${p.away} at ${p.home}` }),
      p.rule ? h("div", { class: "pick-rule" }, ruleTag(D, p.rule)) : null),
    h("div", { class: "pick-viz" },
      Number.isFinite(p.model_line) && Number.isFinite(p.line) ? numberLine(p.model_line, p.line, isTotal) : null,
      comparison(pickRows(p, game), "At selection · absolute errors in points"),
      openSide != null && openSide !== p.line ? comparison(pickRows({ ...p, line: openSide }, game), "Opening line · absolute errors in points") : null,
      // Once the game tips, the last pre-tip line is the close: show it and the CLV.
      p.close_line != null && p.clv != null &&
        (game?.result || ["STATUS_IN_PROGRESS", "STATUS_HALFTIME", "STATUS_FINAL"].includes(game?.status) ||
          Date.parse(p.tipoff) <= Date.now())
        ? h("div", { class: "viz-label" },
            h("span", { text: "Closing line " + (isTotal ? p.close_line : fmt.line(p.close_line)) }),
            h("b", { class: p.clv > 0 ? "tone-up" : p.clv < 0 ? "tone-down" : "", text: "CLV " + fmt.signed(p.clv) + " pts" }))
        : null,
      probTrack(p.prob, p.price),
      openSide != null && openSide !== p.line
        ? h("div", { class: "note" },
            h("strong", { text: "Check lineup news before betting" }),
            h("div", {}, "Open ", isTotal ? openSide : fmt.line(openSide),
              " → pick ", isTotal ? p.line : fmt.line(p.line),
              " · ", fmt.num(Math.abs(p.line - openSide)), " pts ",
              (p.line - openSide) * (p.side === "over" ? -1 : 1) > 0
                ? "against the selected side" : "toward the selected side"))
        : null),
    h("div", { class: "stats-row" },
      // A rule pick was chosen by its rule; EV and edge are only the model's opinion of it.
      h("div", { title: p.rule ? "The model's view of this bet. The rule, not the EV, selected it." : null },
        h("span", { text: "EV" }), h("b", { text: fmt.pct(p.ev) }), p.rule ? h("small", { class: "model-view", text: "model view" }) : null),
      h("div", { title: p.rule ? "The model's view of this bet. The rule, not the edge, selected it." : null },
        h("span", { text: "Raw edge" }), h("b", { text: fmt.num(p.raw_edge) }), p.rule ? h("small", { class: "model-view", text: "model view" }) : null),
      h("div", {}, h("span", { text: "Stake" }), h("b", { text: p.units + "u" })),
      h("div", {}, h("span", { text: "Result" }), h("b", { text: p.result === "pending" ? "—" : p.result }))),
    h("div", { class: "pick-actions" },
      h("a", { href: "#matchup?" + new URLSearchParams({ away, home, neutral: p.neutral ? 1 : 0 }), text: "Compare teams" }),
      h("a", { href: "#games?id=" + p.game_id, text: "Game detail" })));
}

// Latest consecutive recorded finals this season. Unknown lines and pushes break runs.
export function trends(games, day) {
  const year = Number(day.slice(0, 4)) - (day.slice(5, 7) < "07" ? 1 : 0);
  const byTeam = new Map(), seen = new Set();
  const finals = games.filter(g => g.result && g.date >= year + "-07-01" && g.date <= day)
    .sort((a,b) => b.date.localeCompare(a.date) || (b.tipoff || "").localeCompare(a.tipoff || ""));
  for (const g of finals) {
    if (g.id != null && seen.has(g.id)) continue;
    if (g.id != null) seen.add(g.id);
    const line = g.close?.home_spread;
    const { home_score: home, away_score: away } = g.result;
    const valid = [home, away, line].every(Number.isFinite) && g.id != null;
    for (const sign of [1, -1]) {
      const team = sign === 1 ? g.home : g.away;
      if (!byTeam.has(team)) byTeam.set(team, []);
      byTeam.get(team).push({ g, opponent: sign === 1 ? g.away : g.home,
        line: sign * line, margin: valid ? sign * (home - away + line) : null });
    }
  }
  const stories = [];
  for (const [team, rows] of byTeam) {
    const positive = rows[0].margin > 0;
    const run = [];
    for (const row of rows) {
      if (!row.margin || (row.margin > 0) !== positive) break;
      run.push(row);
    }
    if (run.length >= 5) stories.push({ team, positive, run });
  }
  return stories.sort((a,b) => b.run.length - a.run.length).slice(0, 3);
}

function notebook(stories) {
  return h("aside", { class: "notebook" }, h("h3", { text: "The short list" }),
    stories.map(({ team, positive, run }) => h("article", {},
      h("h4", { text: team + (positive ? " covers " : " misses ") + run.length + " straight" }),
      h("p", { text: run.at(-1).g.date + " to " + run[0].g.date }),
      h("details", {}, h("summary", { text: "Inspect " + run.length + " games" }),
        run.map(({g, opponent, line, margin}) => h("a", { href: "#games?" + new URLSearchParams({ id: g.id }) },
          h("b", { text: g.date + " · vs " + opponent }),
          h("span", { text: "Spread " + fmt.line(line) + " · ATS margin " + fmt.signed(margin, 1) })))))),
    h("p", { text: "Latest recorded finals this season against the closing spread. Pushes and missing lines break a run. Five games minimum. These patterns alone don’t establish an edge." }));
}

// ---- a game square: who, the line, our line, and the bet between them. Tap for the preview.
const PHASE = { live: "Tipped", waiting: "Awaiting the final", final: "Final", off: "Called off" };
const shownScores = new Map(); // so a number swells only when it changes
const tidy = (v) => fmt.num(v).replace(/\.0$/, "");
const say = (g, v) => (!Number.isFinite(v) ? "—" : fmt.line(+(lineOf(g).home_spread > 0 ? -v : v).toFixed(1))); // both spreads are said for the team DraftKings favors, so the two numbers compare at a glance
// Under "Your teams" a game can be tomorrow's, so there it says so.
const tipOf = (g) => (state.early.has(g.id) ? `Tomorrow ${tipTime(g.tipoff).replace(" ET", "")}` : tipTime(g.tipoff));
// What a game shows however it is drawn: the bet between our number and the line, how it stands, and its link.
export function reading(g, D, A, open) {
  const ph = phase(g), sc = scoreOf(g), b = betsOn(D, g, A).main, c = lineOf(g);
  const how = b && sc ? Math.sign(margin(b, sc)) : null, done = ph === "final" && how != null, mine = b?.market === "total" && !done && !(b.side === "over" ? how > 0 : how < 0);
  // A total isn't winning or losing until it is decided, so its square stays orange and says the pace.
  const tone = how == null || mine ? "ahead" : ["bad", "even", "good"][how + 1];
  const note = !b ? "" : done ? outcome(b, sc).text : sc ? (b.market === "total" && !mine ? (b.side === "over" ? "Over is in" : "Under is beaten") : standing(b, sc, D.sport.minutes) || "Under way") : b.paper ? numberText(b.paper, D) : ph === "next" ? `${fmt.num(Math.abs(b.gap))} apart` : PHASE[ph];
  const bet = b ? h("b", {}, h("i", { class: "mark", "aria-hidden": "true", text: done ? (how > 0 ? "✓" : how < 0 ? "✕" : "") : "" }), betText(D, g, b)) : h("b", { text: Number.isFinite(c.home_spread) || Number.isFinite(c.total) ? "We match the line" : "No line yet" });
  return { ph, sc, b, c, fav: c.home_spread > 0 ? "away" : "home", note, bet, attrs: { "data-key": g.id, "data-tone": tone, href: "#matchup?" + new URLSearchParams({ ...(D.home ? {} : { sport: D.sport.id }), game: g.id, away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 }),
    onclick: (e) => { if (e.metaKey || e.ctrlKey || e.shiftKey || e.button) return; e.preventDefault(); open(g, e.currentTarget); } } };
}
// A score that swells when it changes.
function scored(g, k, sc, cls = "") {
  const v = sc[k], id = `${g.id}:${k}`, num = h("span", { class: cls, text: v });
  if (shownScores.has(id) && shownScores.get(id) !== v) requestAnimationFrame(() => bump(num));
  shownScores.set(id, v);
  return num;
}
const lineText = (D, g, c, fav) => [Number.isFinite(c.home_spread) ? `${abbr(D, g[fav])} ${say(g, c.home_spread)}` : null, Number.isFinite(c.total) ? tidy(c.total) : null].filter(Boolean).join(" · ");
function gameSquare(g, D, A, open) {
  const { ph, sc, b, c, fav, note, bet, attrs } = reading(g, D, A, open), m = g.model || {};
  const row = (team, r, k) => h("div", { class: "game-team" }, crest(D, team), h("b", { title: team }, h("span", { class: "long", text: team }), h("span", { class: "short", text: abbr(D, team) }), r?.rank ? h("small", { text: "#" + r.rank }) : null),
    sc ? scored(g, k, sc, sc.final && sc[k] < sc[k === "home" ? "away" : "home"] ? "lose" : "") : h("span", { class: "proj", text: fmt.num(g.proj?.[k + "_pts"], 0) }));
  // A final adds a third column: the same two numbers as they really landed.
  const fin = sc?.final, real = (v) => (fin ? h("b", { text: v }) : null);
  const lines = h("div", { class: "sq-lines" + (fin ? " fin" : "") }, h("span"), h("small", { text: "Line" }), h("small", { text: "Ours" }), fin ? h("small", { text: "Final" }) : null,
    h("span", {}, h("span", { class: "long", text: "Spread " }), Number.isFinite(c.home_spread) || fin ? abbr(D, g[fav]) : h("span", { class: "short", text: "Spread" })), h("span", { text: say(g, c.home_spread) }), h("b", { text: say(g, m.home_line) }), real(fin && say(g, sc.away - sc.home)),
    h("span", { text: "Total" }), h("span", { text: Number.isFinite(c.total) ? tidy(c.total) : "—" }), h("b", { text: Number.isFinite(m.total) ? tidy(m.total) : "—" }), real(fin && String(sc.away + sc.home)));
  return h("a", { class: `game sq tilt ${ph}` + (b?.paper ? " picked" : ""), ...attrs },
    h("div", { class: "game-top" }, ph === "live" ? h("span", { class: "live" }, h("i"), sc?.text || PHASE.live) : h("span", { text: PHASE[ph] || tipOf(g) }), h("span", { text: sc && g.proj ? `we said ${Math.round(g.proj.away_pts)}-${Math.round(g.proj.home_pts)}` : g.neutral ? "Neutral" : "" })),
    h("div", { class: "game-teams" }, !sc && g.proj ? h("small", { class: "proj-label", text: "Projected score" }) : null, row(g.away, g.ar, "away"), row(g.home, g.hr, "home")), ph === "next" && lineText(D, g, c, fav) ? h("small", { class: "sq-line", text: lineText(D, g, c, fav) }) : null, lines,
    h("div", { class: "sq-bet" }, h("small", { text: b ? (b.paper ? "Paper pick" : "Our lean") : "No lean" }), bet, h("small", { class: "sq-note", text: note })));
}
// The same game in one line, for a long slate.
export function gameRow(g, D, A, open) {
  const { ph, sc, b, c, fav, note, bet, attrs } = reading(g, D, A, open);
  const team = (k) => [h("span", { class: "long", text: g[k] }), h("span", { class: "short", text: abbr(D, g[k]) }), sc ? [" ", scored(g, k, sc)] : null];
  const line = lineText(D, g, c, fav);
  return h("a", { class: `gl ${ph}` + (b?.paper ? " picked" : ""), title: b?.paper ? "Paper pick" : null, ...attrs }, h("span", { class: "bet-who" }, crest(D, g.away, 28), crest(D, g.home, 28)),
    h("div", { class: "gl-main" }, h("b", {}, team("away"), sc ? ", " : " at ", team("home")), h("small", {}, ph === "live" ? h("span", { class: "live" }, h("i"), sc?.text || PHASE.live) : PHASE[ph] || tipOf(g), line ? h("span", { class: "gl-line" + (ph === "next" ? "" : " long"), text: line }) : null)),
    h("div", { class: "sq-bet" }, bet, h("small", { class: "sq-note", text: note })));
}

// "2h 14m" until the next tip; ticks while the view is on screen.
function countdown(next, tipped) {
  const el = h("span");
  let due = true;
  const tick = () => {
    const ms = Date.parse(next.tipoff) - Date.now(), m = Math.max(0, Math.ceil(ms / 60000));
    if (ms <= 0 && due) { due = false; setTimeout(tipped); }
    el.textContent = ms <= 0 ? "now" : ms < 60000 ? Math.ceil(ms / 1000) + "s" : m < 60 ? m + "m" : `${Math.floor(m / 60)}h ${m % 60}m`;
  };
  tick();
  const id = setInterval(() => (el.isConnected ? tick() : clearInterval(id)), 1000);
  return el;
}

export default function render(root, D) {
  const day = D.meta.today;
  if (state.sport !== D.sport.id) Object.assign(state, { sport: D.sport.id, board: null, mode: "gap", finals: null, whole: false });
  const todays = D.picks.filter((p) => p.date === day);
  const slate = D.games.filter((g) => g.date === day);
  const lined = slate.filter((g) => lineOf(g).home_spread != null || lineOf(g).total != null);
  const A = advice(D), of = (g) => A.get(g.date + ":" + g.id) || {};
  const T = [...A.values()].flatMap((m) => Object.values(m)).filter((a) => a.lead && !a.split).sort((a, b) => (a.bet.tipoff || "").localeCompare(b.bet.tipoff || ""));
  const todayT = T.filter((a) => a.bet.date === day);
  const isPick = (g, m) => !!of(g)[m]?.lead && !of(g)[m].split;
  const hasPaper = (D.shadow?.rules || []).length || (D.shadow?.picks || []).length;
  // Open on the market that has a paper pick, when only one does.
  state.board ||= todayT.length && todayT.every((a) => a.market === "total") ? "total" : "spread";

  // ---- the stage: every game, dropped where model and market part
  const board = h("div", { class: "board" }), pickMarket = h("div", { class: "filters", style: "margin:0" }), said = h("p", { class: "sub" }), head = h("h3");
  // Every way into a game opens its preview over this page; the arrows step through what is on screen.
  let shown = [];
  const square = (g) => root.querySelector(`[data-key="${CSS.escape(String(g.id))}"]`);
  const openGame = (g, from = null, restore = false) => preview(D, g, { from: restore ? null : from || square(g), restore, games: shown.some((x) => x.id === g.id) ? shown : [g],
    home: square, closed: (last) => square(last)?.focus({ preventScroll: true }) });
  // Finals to replay: today's once a few are in, the last slate's until then.
  const finals = () => { const now = slate.filter((g) => scoreOf(g)?.final && landed(g, state.board) != null); const L = lastFinals(D);
    return now.length >= Math.min(5, slate.length || 1) || !L.date ? { games: now, when: "today" } : { games: L.games.filter((g) => landed(g, state.board) != null), when: shortDate(L.date) }; };
  const drawBoard = (still = false) => {
    const F = finals(), result = state.mode === "result" && F.games.length > 0;
    pickMarket.replaceChildren(...(F.games.length ? [segmented([["gap", "Where we differ"], ["result", "What happened"]], result ? "result" : "gap", (v) => { state.mode = v; drawBoard(); })] : []),
      segmented([["spread", "Spreads"], ["total", "Totals"]], state.board, (v) => { state.board = v; drawBoard(); }));
    head.replaceChildren(result ? `What happened${F.when === "today" ? " so far today" : " on " + F.when}` : "Where the model and DraftKings disagree", info("This chart", result ? "Each ball rolled from our gap to the final score, measured against the same line. Green means our lean was right, red means it was wrong. A coin gets 50%." : "Each ball is a game, landing on the gap in points between our number and the line. Orange hasn't finished, faded is under way, and finals turn green if our lean was right or red if it wasn't." + (todayT.length ? " A ring marks a paper pick." : "")));
    const called = F.games.map((g) => gapOf(g, state.board) * landed(g, state.board)).filter(Boolean), right = called.filter((v) => v > 0).length;
    said.textContent = result ? `Our lean was right on ${right} of ${called.length}, about ${Math.round((100 * right) / (called.length || 1))}%.` : "Farther from the middle, bigger gap.";
    gapBoard(board, result ? F.games : slate, state.board, { D, open: (g) => openGame(g), result, still, pick: (g, m) => (g.date === day && isPick(g, m) ? selection(of(g)[m].bet) : null) });
  };
  const fact = h("dl", { class: "facts" }), anyScore = () => slate.some((g) => phase(g) === "live" && scoreOf(g));
  const count = (k) => todayT.filter((a) => stageOf(a) === k).length;
  const drawFacts = () => {
    const live = slate.filter((g) => phase(g) === "live").length, next = slate.filter((g) => phase(g) === "next").sort((a, b) => a.tipoff.localeCompare(b.tipoff))[0];
    const one = (k, v, c) => h("div", {}, h("dt", { text: k }), h("dd", { class: c }, v));
    fact.replaceChildren(...[one(slate.length === 1 ? "game today" : "games today", String(slate.length)), live ? one(anyScore() ? "under way" : "tipped off", String(live)) : null,
      next ? one(live ? "to the next tip" : "to tip-off", countdown(next, tipped), "clock") : null,
      hasPaper && todayT.length && !bets ? one(`of ${todayT.length} paper pick${todayT.length === 1 ? "" : "s"} still there`, String(count("open"))) : null].filter(Boolean));
  };
  const asOf = h("p", { class: "as-of" });
  const drawAsOf = () => {
    asOf.textContent = `Lines as of ${tipTime(D.meta.generated)}` + (scoresAt() ? ` · scores as of ${tipTime(new Date(scoresAt()).toISOString())}`
      : slate.some((g) => phase(g) !== "next") ? " · finals arrive with our next update" : "")
      + (slate.some((g) => g.first_look) ? " · a first look, until this morning's full update" : "");
  };
  // The card's bets, each with where it stands. Without a card, or a bet on it, one line says how the paper book is doing.
  const cardRows = () => { const mine = cardPicks(D), far = reach(D); return mine ? [...tonight(D, mine).rows.map((r) => r.p).filter((p) => p.date === day), ...book(mine, day).open.filter((p) => p.date > day)].sort((a, b) => far(a) - far(b) || (a.tipoff || "").localeCompare(b.tipoff || "")) : []; };
  const bets = cardRows().length ? h("section", { class: "card today-card" }) : null;
  let paper = D.meta.picks_paused && hasPaper ? paperLine(D) : null;
  const drawBets = () => bets?.replaceChildren(h("header", { class: "card-head" }, h("h3", {}, "On the card", info("On the card", "The few bets one bankroll would make, still on paper. Tap one for its game. " + PRICE_KEY)), cardTally(D)),
    betList(D, cardRows(), { open: (g, row) => openGame(g, row), took: () => true, brief: true }), h("a", { class: "more-link", href: "#paper", text: "All bets" }));
  // The bets we trust most lead the page: the ones still at our number, then the rest, the best expected return first. Finished ones go last.
  const sureRows = () => { const mine = confident(D) || [], far = reach(D); return [...tonight(D, mine).rows.filter((r) => r.p.date === day || (r.p.date > day && r.at === "next")).map((r) => ({ p: r.p, done: Boolean(r.o) }))].sort((a, b) => a.done - b.done || far(a.p) - far(b.p) || b.p.predicted - a.p.predicted).map((r) => r.p); };
  const sure = sureRows().length ? h("section", { class: "card today-card" }) : null;
  const drawSure = () => {
    if (!sure) return;
    const rows = sureRows(), n = state.sure ? rows.length : atFirst(rows.length, innerWidth < 700 ? 4 : 6), X = confidenceWords(D), B = book(confident(D), D.meta.today), had = X.past ? rows.filter((p) => !reach(D)(p)).length : 0;
    sure.replaceChildren(h("header", { class: "card-head" }, h("h3", {}, "Higher confidence", info("Higher confidence", X.how + " " + X.look)), h("p", { class: "tally" }, h("b", { text: B.graded.length ? B.record : "0-0" }), ...(B.graded.length ? [" ", h("b", { class: "tone-" + (tone(B.units) || "even"), text: fmt.units(B.units) })] : [])),
      h("p", { class: "muted", text: `${rows.length} bet${rows.length === 1 ? "" : "s"} on paper, ${had && had < rows.length ? `the ${had} still at our number first` : "the best expected return first"}.${X.past ? "" : " Nothing is proven in this league yet."}` })),
    betList(D, rows.slice(0, n), { open: (g, row) => openGame(g, row), took: () => Boolean(X.past), brief: true }),
    ...(rows.length > n ? [h("button", { type: "button", class: "btn more", text: `Show all ${rows.length}`, onclick: () => { state.sure = true; drawSure(); } })] : []));
  };
  // A sport with no card yet shows its test bets instead: every rule's, a tile each, turning over as games end.
  const testRows = () => (hasCard(D) || !hasPaper ? [] : tonight(D).rows.filter((r) => r.p.date === day && !r.p.late));
  const tests = testRows().length ? h("section", { class: "card today-tests" }) : null;
  const drawTests = () => {
    if (!tests) return;
    const all = testRows(), n = (t) => all.filter((r) => r.o?.tone === t).length, done = all.filter((r) => r.o).length, left = all.length - done, later = tonight(D).rows.filter((r) => r.p.date > day).length, tally = `${n("W")}-${n("L")}${n("P") ? `-${n("P")}` : ""}`, place = { live: 0, waiting: 1, next: 2, done: 3 }, rows = all.sort((a, b) => place[a.at] - place[b.at] || Boolean(b.p.confident) - Boolean(a.p.confident) || (a.p.tipoff || "").localeCompare(b.p.tipoff || ""));
    const few = state.tests ? rows : rows.slice(0, 12);
    tests.replaceChildren(h("header", { class: "card-head" }, h("h3", { text: `Test bets today${done ? `: ${tally}` : ""}${left ? `${done ? "," : ":"} ${left} still out` : ""}` }), h("p", { class: "muted", text: "A test of every rule, not a list to follow." + (later ? ` ${later} more on later games.` : "") })),
      h("div", { class: "tests" }, few.map(({ p, g, o, sc, at }) => {
        const key = [p.date, p.game_id, p.rule, p.market].join(), known = slate.find((x) => String(x.id) === String(p.game_id)), tone = o ? { W: "good", L: "bad" }[o.tone] || "even" : "ahead";
        const el = h(known ? "button" : "div", { type: known ? "button" : null, class: "test", "data-tone": tone, title: ruleName(D, p.rule), onclick: known ? () => openGame(known) : null },
          h("b", {}, h("i", { class: "mark", "aria-hidden": "true", text: o ? { W: "✓", L: "✕" }[o.tone] || "" : "" }), known ? betText(D, known, p) : selection(p)),
          h("small", { text: `${known ? `${abbr(D, known.away)}${sc ? ` ${sc.away}, ` : " at "}${abbr(D, known.home)}${sc ? ` ${sc.home}` : ""}` : p.matchup || ""}${o ? "" : at === "next" ? ` · ${tipTime(p.tipoff).replace(" ET", "")}` : ""}` }));
        if (o && !state.turned.has(key)) { state.turned.add(key); turn(el, 150 + few.length * 20); }
        return el;
      })), ...(rows.length > few.length ? [h("button", { type: "button", class: "btn more", text: `Show all ${rows.length}`, onclick: () => { state.tests = true; drawTests(); } })] : []), h("a", { class: "more-link", href: "#paper", text: "All bets" }));
  };
  const hero = stage(longDate(day).replace(/, \d{4}$/, ""), null, null, sure || bets || tests ? null : paper);
  hero.classList.add("bare");
  hero.querySelector(".stage-head").append(fact);
  hero.querySelector(".stage-head h2").after(asOf);
  root.append(hero);
  if (sure) { drawSure(); root.append(sure); }
  if (bets) { drawBets(); root.append(bets); }
  if (tests) { drawTests(); root.append(tests); }

  const beat = hasPaper ? pulse(D) : null;
  if (beat) root.append(beat);

  // ---- real picks
  const season = summarize(D.picks);
  if (!D.meta.picks_paused || D.picks.length) {
    root.append(h("div", { class: "tiles" },
      tile("Plays today", String(todays.length), todays.length ? todays.map((p) => p.market).filter((v, i, a) => a.indexOf(v) === i).join(" + ") : "nothing cleared the bar"),
      tile("Units at risk", todays.reduce((a, p) => a + p.units, 0) + "u"),
      tile("Season record", `${season.w}-${season.l}${season.p ? "-" + season.p : ""}`, season.winPct == null ? "no graded picks yet" : fmt.pct(season.winPct) + " wins"),
      tile("Season units", fmt.units(season.profit), season.roi == null ? "" : fmt.pct(season.roi) + " ROI", tone(season.profit)),
      tile("Avg closing-line value", season.clv == null ? "—" : fmt.signed(season.clv, 2) + " pts", "price vs final line", tone(season.clv))));
  }
  const gamesById = Object.fromEntries(slate.map((g) => [g.id, g]));
  if (todays.length) root.append(h("div", { class: "picks" }, todays.map((p) => pickCard(p, gamesById[p.game_id], D))));
  else if (!D.meta.picks_paused) root.append(empty("No plays today. The model only bets when its edge clears the vig after being shrunk toward the market. Most days that is a handful of games, some days none."));

  // ---- the games, in two columns: under way, then next, then finished, then tomorrow
  const list = h("div", { class: "slate-groups" }), segWrap = h("span");
  const nextDay = (D.meta.preview || []).filter((g) => g.date > day && g.first).map((g) => withOurs(D, g));
  const canPick = (D.shadow?.rules || []).some((r) => r.status === "candidate" || r.status === "live");
  const draw = () => {
    const q = state.q.toLowerCase(), worst = (g) => betsOn(D, g).main?.size ?? -1;
    const sift = (gs) => {
      let rows = gs.filter((g) => !q || [g.home, g.away, D.fullName(g.home), D.fullName(g.away), abbr(D, g.home), abbr(D, g.away)].some((t) => t.toLowerCase().includes(q)));
      if (state.slate === "lined") rows = rows.filter((g) => lineOf(g).home_spread != null || lineOf(g).total != null);
      if (state.slate === "paper") rows = rows.filter((g) => isPick(g, "spread") || isPick(g, "total"));
      return rows.sort(state.slate === "gaps" ? (a, b) => worst(b) - worst(a) : (a, b) => a.tipoff.localeCompare(b.tipoff));
    };
    // Teams you follow come first, whatever the filter, with tomorrow's game for one that is off today.
    const F = following(D), all = q || state.slate === "paper" ? [...sift(slate), ...sift(nextDay)] : [...slate, ...nextDay];
    const on = new Set(slate.filter((g) => yours(F, g)).flatMap((g) => [g.home, g.away])), byTip = (a, b) => a.tipoff.localeCompare(b.tipoff);
    const mine = F.size ? all.filter((g) => yours(F, g) && (g.date === day || [g.home, g.away].some((t) => F.has(t) && !on.has(t)))).sort(byTip) : [], other = (gs) => gs.filter((g) => !mine.includes(g));
    state.early = new Set(mine.filter((g) => g.date > day).map((g) => g.id));
    const rows = other(sift(slate)), later = other(sift(nextDay)), at = (...ks) => rows.filter((g) => ks.includes(phase(g))), live = at("live"), next = at("next"), done = at("final", "waiting", "off");
    shown = [...mine, ...live, ...next, ...done, ...later];
    const flat = state.look === "list", most = page() * (flat ? 3 : 1);
    const cards = (gs) => h("div", { class: flat ? "game-list" : "slate two" }, gs.map((g) => (flat ? gameRow : gameSquare)(g, D, of(g), openGame)));
    const some = (gs) => h("div", {}, cards(state.whole ? gs : gs.slice(0, most)),
      state.whole || gs.length <= most ? null : h("button", { type: "button", class: "btn more", onclick: () => { state.whole = true; flip(list, draw); }, text: `Show all ${gs.length} games` }));
    const group = (name, gs) => (gs.length ? h("section", {}, h("h4", {}, name, h("span", { text: gs.length })), some(gs)) : null);
    const showFinals = state.finals ?? (state.slate === "paper" || !!q || !(live.length + next.length));
    const parts = [mine.length ? h("section", {}, h("h4", {}, "Your teams", h("span", { text: mine.length })), cards(mine)) : null, group(anyScore() ? "Under way" : "Tipped off", live), group(live.length || done.length ? "Up next" : "Coming up", next),
      done.length ? h("details", { open: showFinals }, h("summary", { onclick: (e) => { state.finals = !e.currentTarget.parentNode.open; } }, "Finished", h("span", { text: done.length })), cards(done)) : null,
      group("Tomorrow", later)].filter(Boolean);
    const none = state.slate === "paper" ? (canPick ? "No paper pick right now. Most openers post between 6 PM and midnight ET, and the rules bet them within minutes." : `No ${D.sport.label} rule is a candidate yet, so there are no paper picks to show. Rules on watch still bet on paper, under Bets.`)
      : slate.length ? "No games match." : "No games today. Good night to look at last night, or spin a surprise matchup.";
    list.replaceChildren(...(parts.length ? parts : [empty(none)]));
  };
  const search = h("input", { class: "input", type: "search", placeholder: "Search team…", "aria-label": "Search team", value: state.q });
  search.addEventListener("input", () => { state.q = search.value; flip(list, draw); });
  const drawSeg = () => segWrap.replaceChildren(segmented([["lined", "Has line"], ...(hasPaper ? [["paper", "Paper picks"]] : []), ["gaps", "Biggest gaps"], ["all", "All"]], state.slate, (v) => { state.slate = v; state.finals = null; drawSeg(); flip(list, draw); }));
  drawSeg();
  const lookWrap = h("span");
  const drawLook = () => lookWrap.replaceChildren(segmented([["squares", "Squares"], ["list", "List"]], state.look, (v) => { state.look = v; try { localStorage.setItem("quant.games", v); } catch { /* it still holds until the page closes */ } drawLook(); flip(list, draw); }));
  drawLook();
  const sheet = card("Games", [null, "Tap a game for its preview. A lean is the side our number favors, not a bet." + (hasPaper ? " Outlined games have a paper pick." : "")],
    h("div", { class: "filters games-bar" }, segWrap, search, lookWrap), list);
  // Until the day's first tip the news is last night; after that it goes below the games.
  const story = recap(D), fresh = nightName(D, lastFinals(D).date) === "Last night";
  if (story && fresh && slate.every((g) => phase(g) === "next")) { story.classList.add("first"); root.append(story); }
  root.append(sheet);
  draw();
  drawFacts();
  drawAsOf();

  // ---- every game on one line: where the model and the market part
  if (lined.length) {
    root.append(h("section", { class: "stage second" }, court(), h("div", { class: "board-head" }, h("div", {}, head, said), pickMarket), board));
    requestAnimationFrame(() => drawBoard());
  }
  const stories = trends(D.games, day);
  if (story && !root.contains(story)) root.append(story);
  if (stories.length || (hasPaper && todayT.length)) root.append(h("div", { class: "foot-notes" }, stories.length ? notebook(stories) : null, todayT.length ? h("p", { class: "sub agree-note", text: AGREEMENT[D.sport.id] }) : null));

  // ---- the page keeps up with the games
  const refresh = () => {
    const key = document.activeElement?.closest?.("[data-key]")?.dataset.key;
    flip(list, draw); drawFacts(); drawAsOf();
    if (paper) { const now = paperLine(D); paper.replaceWith(now); paper = now; }
    drawSure(); drawBets(); drawTests();
    if (lined.length && (state.mode !== "result" || finals().when === "today")) drawBoard(true);
    if (key && !previewing()) root.querySelector(`[data-key="${CSS.escape(key)}"]`)?.focus({ preventScroll: true });
  };
  function tipped() { refresh(); board.querySelectorAll(".ball.on .skin").forEach((b) => b.animate && bump(b)); }
  const onScores = () => (root.contains(hero) ? refresh() : document.removeEventListener("scores", onScores));
  document.addEventListener("scores", onScores);
  const onFollow = () => (root.contains(hero) ? flip(list, draw) : document.removeEventListener("follow", onFollow));
  document.addEventListener("follow", onFollow);
  // Coming back to an entry that had a preview open (Back from another page, or a reload) reopens it.
  const back = history.state?.peek && shown.concat(slate).find((g) => g.id === history.state.peek);
  if (back && !previewing()) requestAnimationFrame(() => root.contains(hero) && openGame(back, null, true));
}
