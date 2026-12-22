import { comparison, pickRows, finalScore } from "../comparison.js";
import { h, fmt, tile, tone, summarize, card, empty, tipTime, longDate, segmented, payout, stage } from "../util.js";
import { ruleTag, ruleName, paperLine } from "../rules.js";
import { advice, adviceNotes, AGREEMENT, modelText, numberText, ruleText } from "../advice.js";
import { gapBoard, gapOf, lineOf, LIVE } from "../viz/gapboard.js";
import { selection } from "./paper.js";

const state = { slate: "lined", q: "", board: "spread" };
const PAGE = 24; // game cards before "Show all"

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
function marketRow(g, market, a) {
  const gap = gapOf(g, market), c = lineOf(g), total = market === "total";
  const model = total ? g.model.total : g.model.home_line, book = total ? c.total : c.home_spread;
  const show = total ? (v) => fmt.num(v) : (v) => fmt.line(+v.toFixed(1));
  const w = gap == null ? 0 : Math.min(50, (Math.abs(gap) / 10) * 50);
  return h("div", { class: "line" + (a?.lead && !a.split ? " picked" : ""), title: gap == null ? "" : `Model is ${fmt.num(Math.abs(gap))} points toward ${total ? (gap > 0 ? "the over" : "the under") : gap > 0 ? g.home : g.away}` },
    h("span", { text: total ? "Total" : "Spread" }),
    h("div", { class: "gap-bar" }, gap ? h("i", { style: `${gap < 0 ? "right" : "left"}:50%;width:${w}%;background:var(--series-${gap < 0 ? 1 : 2})` }) : null),
    h("span", {}, Number.isFinite(book) ? (total ? String(book) : fmt.line(book)) : "no line", " → ", h("b", { text: Number.isFinite(model) ? show(model) : "—" })));
}

function gameCard(g, D, A = {}) {
  const done = finalScore(g.result), live = LIVE.has(g.status);
  const picked = [A.spread, A.total].some((a) => a?.lead && !a.split);
  const row = (team, r, pts, other) => h("div", { class: "game-team" }, h("small", { text: r?.rank ? "#" + r.rank : "" }), h("b", { text: team, title: team }),
    h("span", { class: done && pts < other ? "lose" : "", text: done ? pts : fmt.num(pts, 0) }));
  const [a, b] = done ? [g.result.away_score, g.result.home_score] : [g.proj?.away_pts, g.proj?.home_pts];
  return h("a", { class: "game tilt" + (picked ? " picked" : ""), href: "#matchup?" + new URLSearchParams({ game: g.id, away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 }) },
    h("div", { class: "game-top" }, live ? h("span", { class: "live" }, h("i"), "Under way") : h("span", { text: done ? "Final" : tipTime(g.tipoff) }),
      h("span", { text: [g.neutral && "Neutral", !done && "projected"].filter(Boolean).join(" · ") })),
    h("div", {}, row(g.away, g.ar, a, b), row(g.home, g.hr, b, a)),
    h("div", { class: "lines" }, marketRow(g, "spread", A.spread), marketRow(g, "total", A.total)),
    ...adviceNotes(A, D));
}

// The candidate rules' bets, one ticket a side: still to play first, then those whose number can
// still be had, then by tip time. The model's agreement doesn't rank them (see AGREEMENT).
function tickets(picks) {
  const over = (a) => a.done || Date.parse(a.bet.tipoff) <= Date.now();
  return picks.filter((a) => a.lead && !a.split).sort((a, b) => over(a) - over(b) || (a.worse > 0) - (b.worse > 0) || (a.bet.tipoff || "").localeCompare(b.bet.tipoff || ""));
}
function ticket(a, D) {
  const p = a.bet, day = p.date > D.meta.today ? "Tomorrow " : "";
  return h("a", { class: "ticket", href: "#paper?" + new URLSearchParams({ rule: a.rules[0] }), title: a.rules.map((r) => ruleName(D, r)).join("\n") },
    h("small", {}, h("span", { class: "chip " + p.market, text: p.market }), " " + day + tipTime(p.tipoff)),
    h("b", { text: selection(p) }), h("small", { text: p.matchup || `${p.away} at ${p.home}` }),
    h("small", { text: modelText(a) }), h("small", { text: ruleText(D, a) }),
    h("div", { class: "foot" }, h("span", { text: fmt.price(p.price) }), h("span", { class: "muted", text: numberText(a) })));
}

// "2h 14m" until the next tip; ticks while the view is on screen.
function countdown(next) {
  const el = h("span");
  const tick = () => {
    const m = Math.max(0, Math.round((Date.parse(next.tipoff) - Date.now()) / 60000));
    el.textContent = m < 1 ? "now" : m < 60 ? m + "m" : `${Math.floor(m / 60)}h ${m % 60}m`;
  };
  tick();
  const id = setInterval(() => (el.isConnected ? tick() : clearInterval(id)), 15000);
  return el;
}

export default function render(root, D) {
  const day = D.meta.today;
  const todays = D.picks.filter((p) => p.date === day);
  const slate = D.games.filter((g) => g.date === day);
  const lined = slate.filter((g) => lineOf(g).home_spread != null || lineOf(g).total != null);
  const next = slate.filter((g) => !g.result && Date.parse(g.tipoff) > Date.now()).sort((a, b) => a.tipoff.localeCompare(b.tipoff))[0];
  const A = advice(D), of = (g) => A.get(g.date + ":" + g.id) || {};
  const T = tickets([...A.values()].flatMap((m) => Object.values(m))), todayT = T.filter((a) => a.bet.date === day);
  const isPick = (g, m) => !!of(g)[m]?.lead && !of(g)[m].split;
  const hasPaper = (D.shadow?.rules || []).length || (D.shadow?.picks || []).length;

  // ---- the stage: every game, dropped where model and market part
  const board = h("div", { class: "board" }), pickMarket = h("span");
  const openGame = (g) => D.go("matchup", { game: g.id, away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 });
  const drawBoard = () => {
    pickMarket.replaceChildren(segmented([["spread", "Spreads"], ["total", "Totals"]], state.board, (v) => { state.board = v; drawBoard(); }));
    gapBoard(board, slate, state.board, openGame, (g, m) => (isPick(g, m) ? selection(of(g)[m].bet) : null));
  };
  const facts = [["games today", String(slate.length)], ["with a line", String(lined.length)],
    next ? ["to the next tip", "", "clock"] : null, hasPaper ? [`paper pick${todayT.length === 1 ? "" : "s"} today`, String(todayT.length)] : null].filter(Boolean);
  const hero = stage(longDate(day).replace(/, \d{4}$/, ""), null, facts,
    h("div", { style: "display:flex;flex-wrap:wrap;gap:10px 24px;justify-content:space-between;align-items:flex-end" },
      h("div", {}, h("h3", { text: "Where the model and DraftKings disagree" }),
        h("p", { class: "sub", text: "Each ball is a game, landing on the gap in points between our number and the line. Faded games have tipped." + (todayT.length ? " A ring marks a paper pick." : "") })), pickMarket),
    board, D.meta.picks_paused && hasPaper ? paperLine(D) : null);
  const clock = hero.querySelector(".clock");
  if (clock) clock.append(countdown(next));
  root.append(hero);
  requestAnimationFrame(drawBoard);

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
  const agree = todayT.filter((a) => a.edge > 0.05).length, lateN = todayT.filter((a) => a.late).length;
  const open = todayT.filter((a) => !a.done && Date.parse(a.bet.tipoff) > Date.now() && a.worse <= 0).length;
  if (hasPaper && D.meta.picks_paused) {
    root.append(card("What the paper trader would bet", (todayT.length ? `${todayT.length} pick${todayT.length === 1 ? "" : "s"} today from the candidate rules. ${todayT.length > 1 ? `The model leans the same way on ${agree}, and ${open} can still be had at that number or better. ` : ""}${!lateN ? "" : (lateN < todayT.length ? lateN + " were" : lateN > 1 ? "All were" : "It was") + " recorded too late to count in the record. "}` : "Picks from the candidate rules, beside the model's own view. ") + "These rules are still being tested, so nothing here is staked.",
      T.length ? h("div", { class: "tickets", tabindex: 0, role: "group", "aria-label": "Paper picks" }, T.map((a) => ticket(a, D)))
        : empty("No candidate rule has a bet right now. Most openers post between 6 PM and midnight ET, and the rules bet them within minutes."),
      h("p", { class: "sub agree-note", text: AGREEMENT[D.sport.id] })));
  }

  // ---- the slate
  const list = h("div", { class: "slate" }), more = h("div"), segWrap = h("span");
  let whole = false;
  const draw = () => {
    const q = state.q.toLowerCase(), worst = (g) => Math.max(Math.abs(gapOf(g, "spread") ?? -1), Math.abs(gapOf(g, "total") ?? -1));
    let rows = slate.filter((g) => !q || g.home.toLowerCase().includes(q) || g.away.toLowerCase().includes(q));
    if (state.slate === "lined") rows = rows.filter((g) => lineOf(g).home_spread != null);
    if (state.slate === "paper") rows = rows.filter((g) => isPick(g, "spread") || isPick(g, "total"));
    rows.sort(state.slate === "gaps" ? (a, b) => worst(b) - worst(a) : (a, b) => a.tipoff.localeCompare(b.tipoff));
    more.replaceChildren(...(whole || rows.length <= PAGE ? [] : [h("button", { type: "button", class: "btn more", onclick: () => { whole = true; draw(); }, text: `Show all ${rows.length} games` })]));
    list.replaceChildren(...(rows.length ? rows.slice(0, whole ? undefined : PAGE).map((g) => gameCard(g, D, of(g))) : [empty(slate.length ? "No games match." : "No games today.")]));
  };
  const search = h("input", { class: "input", type: "search", placeholder: "Search team…", "aria-label": "Search team", value: state.q });
  search.addEventListener("input", () => { state.q = search.value; draw(); });
  const drawSeg = () => segWrap.replaceChildren(segmented([["lined", "Has line"], ...(hasPaper ? [["paper", "Paper picks"]] : []), ["gaps", "Biggest gaps"], ["all", "All"]], state.slate, (v) => { state.slate = v; drawSeg(); draw(); }));
  drawSeg();
  const stories = trends(D.games, day);
  root.append(h("div", { class: stories.length ? "sheet" : "sheet solo" },
    card("Full slate", "DraftKings' line, then ours. The bar leans blue toward the road team or the under, orange toward the home team or the over." + (todayT.length ? " Outlined games have a paper pick." : ""),
      h("div", { class: "filters" }, segWrap, search), list, more), stories.length ? notebook(stories) : null));
  draw();
}
