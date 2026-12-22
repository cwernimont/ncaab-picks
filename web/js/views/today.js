import { comparison, pickRows } from "../comparison.js";
import { h, fmt, tile, tone, summarize, card, empty, tipTime, shortDate, longDate, segmented, payout, stage } from "../util.js";
import { ruleTag, ruleName, paperLine } from "../rules.js";
import { advice, adviceNotes, AGREEMENT, cameOut, modelText, numberText, ruleText, stageOf } from "../advice.js";
import { abbr, crest } from "../crest.js";
import { bump, flip } from "../motion.js";
import { phase, scoreOf, scoresAt } from "../score.js";
import { gapBoard, gapOf, landed, lineOf, outcomeColor, verdict } from "../viz/gapboard.js";
import { recap, lastFinals } from "../viz/recap.js";
import { selection } from "./paper.js";

const state = { slate: "lined", q: "", board: null, mode: "gap", bets: null, whole: false, finals: null, sport: null };
// How many of each to show at first: a phone gets the short version.
const phone = () => innerWidth < 700, page = () => (phone() ? 8 : 24), show = () => (phone() ? 3 : 8);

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
    h("div", { class: "viz-label" }, h("span", { text: `Win probability vs ${fmt.pct(be)} breakeven` }), h("b", { text: fmt.pct(prob) })),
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

// One market's line on a game card: a bar from the DraftKings line toward the model's number.
// A spread is said as its favorite's, so the row needs no key: "ORE −1.5 → WASH −3.3".
function marketRow(g, market, a, D) {
  const gap = gapOf(g, market), c = lineOf(g), total = market === "total";
  const model = total ? g.model?.total : g.model?.home_line, book = total ? c.total : c.home_spread;
  const show = (v) => (!Number.isFinite(v) ? "—" : total ? fmt.num(v).replace(/\.0$/, "") : Math.abs(v) < 0.05 ? "even" : `${abbr(D, v < 0 ? g.home : g.away)} −${Math.abs(v).toFixed(1).replace(/\.0$/, "")}`);
  const w = gap == null ? 0 : Math.min(50, (Math.abs(gap) / 10) * 50);
  return h("div", { class: "line" + (a?.lead && !a.split ? " picked" : ""), title: gap == null ? "" : `DraftKings, then our number. The model is ${fmt.num(Math.abs(gap))} points toward ${total ? (gap > 0 ? "the over" : "the under") : gap > 0 ? g.home : g.away}` },
    h("span", { text: total ? "Total" : "Spread" }),
    h("div", { class: "gap-bar" }, gap ? h("i", { style: `${gap < 0 ? "right" : "left"}:50%;width:${w}%;background:${outcomeColor(verdict(g, market))}` }) : null),
    h("span", {}, Number.isFinite(book) ? show(book) : "no line", " → ", h("b", { text: show(model) })));
}

const PHASE = { live: "Tipped, no live score", waiting: "Awaiting the final", final: "Final", off: "Called off" };
const shownScores = new Map(); // so a number swells only when it changes
function gameCard(g, D, A = {}) {
  const ph = phase(g), sc = scoreOf(g), said = Boolean(sc);
  const picked = [A.spread, A.total].some((a) => a?.lead && !a.split);
  const row = (team, r, k) => {
    const v = said ? sc[k] : g.proj?.[k + "_pts"], other = said ? sc[k === "home" ? "away" : "home"] : 0;
    const num = h("span", { class: said ? (sc.final && v < other ? "lose" : "") : "proj", text: said ? v : fmt.num(v, 0) });
    if (said) { const id = `${g.id}:${k}`; if (shownScores.has(id) && shownScores.get(id) !== v) requestAnimationFrame(() => bump(num)); shownScores.set(id, v); }
    return h("div", { class: "game-team" }, crest(D, team), h("b", { title: team }, team, r?.rank ? h("small", { text: "#" + r.rank }) : null), num);
  };
  const proj = g.proj ? `we said ${Math.round(g.proj.away_pts)}-${Math.round(g.proj.home_pts)}` : "";
  return h("a", { class: `game tilt ${ph}` + (picked ? " picked" : ""), "data-key": g.id, href: "#matchup?" + new URLSearchParams({ game: g.id, away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 }) },
    h("div", { class: "game-top" }, ph === "live" ? h("span", { class: "live" }, h("i"), sc?.text || PHASE.live) : h("span", { text: PHASE[ph] || tipTime(g.tipoff) }),
      h("span", { text: [g.neutral && "Neutral", said ? proj : g.proj && "our score"].filter(Boolean).join(" · ") })),
    h("div", { class: "game-teams" }, row(g.away, g.ar, "away"), row(g.home, g.hr, "home")),
    h("div", { class: "lines" }, marketRow(g, "spread", A.spread, D), marketRow(g, "total", A.total, D)),
    ...adviceNotes(A, D));
}

// The candidate rules' bets, one ticket a side, sorted by what can still be done about them.
const BETS = [["open", "Number still there"], ["moved", "Number gone"], ["live", "Under way"], ["final", "Finished"]];
function ticket(a, D) {
  const p = a.bet, day = p.date > D.meta.today ? "Tomorrow " : "", at = stageOf(a), o = cameOut(a), sc = a.g && scoreOf(a.g);
  return h("a", { class: "ticket " + at, "data-key": p.date + p.game_id + p.market, href: a.g ? "#matchup?" + new URLSearchParams({ game: p.game_id, away: p.away, home: p.home, neutral: a.g.neutral ? 1 : 0 }) : "#paper?" + new URLSearchParams({ rule: a.rules[0] }), title: a.rules.map((r) => ruleName(D, r)).join("\n") },
    h("small", {}, h("span", { class: "chip " + p.market, text: p.market }), " " + (sc?.final ? "Final" : sc ? `${sc.away}-${sc.home}, ${sc.text}` : day + tipTime(p.tipoff))),
    h("div", { class: "ticket-sel" }, p.market === "spread" ? crest(D, p.side === "home" ? p.home : p.away, 34) : h("span", { class: "pair" }, crest(D, p.away, 26), crest(D, p.home, 26)), h("b", { text: selection(p) })),
    h("small", { text: (p.matchup || `${p.away} at ${p.home}`) + (sc?.final ? `, ${sc.away}-${sc.home}` : "") }), h("small", { text: modelText(a) }), h("small", { text: ruleText(D, a) }),
    o ? h("span", { class: "stamp " + o.tone, text: o.text }) : null,
    h("div", { class: "foot" }, h("span", { text: fmt.price(p.price) }), h("span", { class: "muted", text: numberText(a, D) })));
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
  if (state.sport !== D.sport.id) Object.assign(state, { sport: D.sport.id, board: null, mode: "gap", bets: null, finals: null, whole: false });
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
  const openGame = (g) => D.go("matchup", { game: g.id, away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 });
  // Finals to replay: today's once a few are in, the last slate's until then.
  const finals = () => { const now = slate.filter((g) => scoreOf(g)?.final && landed(g, state.board) != null); const L = lastFinals(D);
    return now.length >= Math.min(5, slate.length || 1) || !L.date ? { games: now, when: "today" } : { games: L.games.filter((g) => landed(g, state.board) != null), when: shortDate(L.date) }; };
  const drawBoard = (still = false) => {
    const F = finals(), result = state.mode === "result" && F.games.length > 0;
    pickMarket.replaceChildren(...(F.games.length ? [segmented([["gap", "Where we differ"], ["result", "What happened"]], result ? "result" : "gap", (v) => { state.mode = v; drawBoard(); })] : []),
      segmented([["spread", "Spreads"], ["total", "Totals"]], state.board, (v) => { state.board = v; drawBoard(); }));
    head.textContent = result ? `What happened${F.when === "today" ? " so far today" : " on " + F.when}` : "Where the model and DraftKings disagree";
    const called = F.games.map((g) => gapOf(g, state.board) * landed(g, state.board)).filter(Boolean), right = called.filter((v) => v > 0).length;
    said.textContent = result ? `Each ball rolled from our gap to the final score, measured against the same line. Green means our lean was right, red means it was wrong: ${right} right of ${called.length}, about ${Math.round((100 * right) / (called.length || 1))}%. A coin gets 50%.`
      : "Each ball is a game, landing on the gap in points between our number and the line. Orange hasn't finished, faded is under way, and finals turn green if our lean was right or red if it wasn't." + (todayT.length ? " A ring marks a paper pick." : "");
    gapBoard(board, result ? F.games : slate, state.board, { D, open: openGame, result, still, pick: (g, m) => (g.date === day && isPick(g, m) ? selection(of(g)[m].bet) : null) });
  };
  const fact = h("dl", { class: "facts" }), anyScore = () => slate.some((g) => phase(g) === "live" && scoreOf(g));
  const count = (k) => todayT.filter((a) => stageOf(a) === k).length;
  const drawFacts = () => {
    const live = slate.filter((g) => phase(g) === "live").length, next = slate.filter((g) => phase(g) === "next").sort((a, b) => a.tipoff.localeCompare(b.tipoff))[0];
    const one = (k, v, c) => h("div", {}, h("dt", { text: k }), h("dd", { class: c }, v));
    fact.replaceChildren(...[one(slate.length === 1 ? "game today" : "games today", String(slate.length)), live ? one(anyScore() ? "under way" : "tipped off", String(live)) : null,
      next ? one(live ? "to the next tip" : "to tip-off", countdown(next, tipped), "clock") : null,
      hasPaper && todayT.length ? one(`of ${todayT.length} paper pick${todayT.length === 1 ? "" : "s"} still there`, String(count("open"))) : null].filter(Boolean));
  };
  const asOf = h("p", { class: "as-of" });
  const drawAsOf = () => {
    asOf.textContent = `Lines as of ${tipTime(D.meta.generated)}` + (scoresAt() ? ` · scores as of ${tipTime(new Date(scoresAt()).toISOString())}`
      : slate.some((g) => phase(g) !== "next") ? " · no live scores right now, so finals arrive with our next update" : "");
  };
  let paper = D.meta.picks_paused && hasPaper ? paperLine(D) : null;
  const hero = stage(longDate(day).replace(/, \d{4}$/, ""), null, null,
    h("div", { class: "board-head" }, h("div", {}, head, said), pickMarket), board, paper);
  hero.querySelector(".stage-head").append(fact);
  hero.querySelector(".stage-head h2").after(asOf);
  root.append(hero);
  requestAnimationFrame(() => drawBoard());

  // ---- last night, first thing in the day; below the bets once games are on
  const story = recap(D), early = !slate.some((g) => phase(g) !== "next");
  if (story && early) root.append(story);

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

  // ---- what the paper trader would bet
  const bets = h("div", { class: "tickets" }), betSeg = h("div", { class: "filters" }), betMore = h("div");
  const drawBets = (slide = true) => {
    const by = Object.fromEntries(BETS.map(([k]) => [k, T.filter((a) => stageOf(a) === k)])), have = BETS.filter(([k]) => by[k].length);
    const on = by[state.bets]?.length ? state.bets : have[0]?.[0];
    betSeg.replaceChildren(segmented(have.map(([k, label]) => [k, `${label} ${by[k].length}`]), on, (v) => { state.bets = v; drawBets(); }));
    const fill = () => bets.replaceChildren(...(by[on] || []).slice(0, show()).map((a) => ticket(a, D)));
    if (slide) flip(bets, fill); else fill();
    betMore.replaceChildren(...((by[on] || []).length > show() ? [h("button", { type: "button", class: "btn more", text: `See all ${todayT.length} on the slate below`, onclick: () => { state.slate = "paper"; drawSeg(); draw(); sheet.scrollIntoView({ behavior: "smooth", block: "start" }); } })] : []));
  };
  if (hasPaper && D.meta.picks_paused) {
    const lateN = todayT.filter((a) => a.late).length;
    root.append(card("What the paper trader would bet", `${todayT.length ? `${todayT.length} pick${todayT.length === 1 ? "" : "s"} today from the candidate rules. ${!lateN ? "" : `${lateN < todayT.length ? lateN + (lateN > 1 ? " were" : " was") : lateN > 1 ? "All were" : "It was"} written down too late to count in the record. `}` : "Picks from the candidate rules, beside the model's own view. "}These rules are still being tested, so nothing here is staked.`,
      T.length ? [betSeg, bets, betMore] : empty((D.shadow.rules || []).some((r) => r.status === "candidate" || r.status === "live") ? "No candidate rule has a bet right now. Most openers post between 6 PM and midnight ET, and the rules bet them within minutes." : `No ${D.sport.label} rule is a candidate yet, so there is nothing to suggest. Every rule on watch still bets on paper, under Paper trades.`),
      h("p", { class: "sub agree-note", text: AGREEMENT[D.sport.id] })));
  }
  if (story && !early) root.append(story);

  // ---- the slate: under way, then next, then finished
  const list = h("div", { class: "slate-groups" }), segWrap = h("span");
  const draw = () => {
    const q = state.q.toLowerCase(), worst = (g) => Math.max(Math.abs(gapOf(g, "spread") ?? -1), Math.abs(gapOf(g, "total") ?? -1));
    let rows = slate.filter((g) => !q || g.home.toLowerCase().includes(q) || g.away.toLowerCase().includes(q));
    if (state.slate === "lined") rows = rows.filter((g) => lineOf(g).home_spread != null);
    if (state.slate === "paper") rows = rows.filter((g) => isPick(g, "spread") || isPick(g, "total"));
    rows.sort(state.slate === "gaps" ? (a, b) => worst(b) - worst(a) : (a, b) => a.tipoff.localeCompare(b.tipoff));
    const at = (...ks) => rows.filter((g) => ks.includes(phase(g))), live = at("live"), next = at("next"), done = at("final", "waiting", "off");
    const cards = (gs) => h("div", { class: "slate" }, gs.map((g) => gameCard(g, D, of(g))));
    const some = (gs) => h("div", {}, cards(state.whole ? gs : gs.slice(0, page())),
      state.whole || gs.length <= page() ? null : h("button", { type: "button", class: "btn more", onclick: () => { state.whole = true; flip(list, draw); }, text: `Show all ${gs.length} games` }));
    const group = (name, gs, body) => (gs.length ? h("section", {}, h("h4", {}, name, h("span", { text: gs.length })), body || cards(gs)) : null);
    const showFinals = state.finals ?? (state.slate === "paper" || !!q || !(live.length + next.length));
    const parts = [group(anyScore() ? "Under way" : "Tipped off", live, some(live)),
      group(live.length || done.length ? "Up next" : "Coming up", next, some(next)),
      done.length ? h("details", { open: showFinals }, h("summary", { onclick: (e) => { state.finals = !e.currentTarget.parentNode.open; } }, "Finished", h("span", { text: done.length })), cards(done)) : null].filter(Boolean);
    list.replaceChildren(...(parts.length ? parts : [empty(slate.length ? "No games match." : "No games today. Good night to look at last night, or spin a surprise matchup.")]));
  };
  const search = h("input", { class: "input", type: "search", placeholder: "Search team…", "aria-label": "Search team", value: state.q });
  search.addEventListener("input", () => { state.q = search.value; flip(list, draw); });
  const drawSeg = () => segWrap.replaceChildren(segmented([["lined", "Has line"], ...(hasPaper ? [["paper", "Paper picks"]] : []), ["gaps", "Biggest gaps"], ["all", "All"]], state.slate, (v) => { state.slate = v; state.finals = null; drawSeg(); flip(list, draw); }));
  drawSeg();
  const stories = trends(D.games, day);
  const sheet = h("div", { class: stories.length ? "sheet" : "sheet solo" },
    card("Full slate", "DraftKings' line, then ours. The bar leans left toward the road team or the under, right toward the home team or the over. It turns green or red once the final proves us right or wrong." + (todayT.length ? " Outlined games have a paper pick." : ""),
      h("div", { class: "filters" }, segWrap, search), list), stories.length ? notebook(stories) : null);
  root.append(sheet);
  draw();
  drawBets(false);
  drawFacts();
  drawAsOf();

  // ---- the page keeps up with the games
  const refresh = () => {
    const key = document.activeElement?.closest?.("[data-key]")?.dataset.key;
    flip(list, draw); drawBets(); drawFacts(); drawAsOf();
    if (paper) { const now = paperLine(D); paper.replaceWith(now); paper = now; }
    if (state.mode === "result") { if (finals().when === "today") drawBoard(true); } else drawBoard(true);
    if (key) root.querySelector(`[data-key="${CSS.escape(key)}"]`)?.focus({ preventScroll: true });
  };
  function tipped() { refresh(); board.querySelectorAll(".ball.on .skin").forEach((b) => b.animate && bump(b)); }
  const onScores = () => (root.contains(hero) ? refresh() : document.removeEventListener("scores", onScores));
  document.addEventListener("scores", onScores);
}
