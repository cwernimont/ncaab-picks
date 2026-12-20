import { comparison, pickRows, gameRows, finalScore } from "../comparison.js";
import { h, fmt, tile, tone, summarize, card, empty, tipTime, longDate, segmented, payout } from "../util.js";
import { viewHead } from "../app.js";
import { ruleTag, paperLine } from "../rules.js";

const state = { slate: "lined", q: "" };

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

function slateRow(g, D) {
  const c = g.close || g.first || {};
  const model = g.model.home_line; // home-perspective fair line
  const gap = !Number.isFinite(model) || !Number.isFinite(c.home_spread) ? null : model - c.home_spread;
  const w = gap == null ? 0 : Math.min(50, (Math.abs(gap) / 10) * 50);
  return h("div", {
    class: "game-row", role: "button", tabindex: 0,
    onkeydown: e => { if (["Enter", " "].includes(e.key)) { e.preventDefault(); e.currentTarget.click(); } },
    onclick: () => D.go("matchup", { away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 }),
  },
    h("div", { class: "teams" }, `${g.away} at ${g.home}`,
      h("small", { text: (finalScore(g.result) ? `Final ${g.result.away_score}-${g.result.home_score}` : tipTime(g.tipoff)) + (g.neutral ? " · neutral" : "") })),
    h("div", { class: "small num hide-sm" }, h("div", { class: "muted", text: "Model / Market" }),
      `${fmt.signed(model)} / ${fmt.line(c.home_spread)}`),
    h("div", { class: "hide-sm" }, h("div", { class: "small muted", text: gap == null ? "No line" : `Gap ${fmt.num(Math.abs(gap))}` }),
      h("div", { class: "gap-bar" }, gap == null ? null : h("i", { style: gap < 0 ? `right:50%;width:${w}%` : `left:50%;width:${w}%` }))),
    h("div", { class: "small num", style: "text-align:right" }, h("div", { class: "muted", text: "Total" }),
      `${fmt.num(g.model.total)} / ${c.total ?? "—"}`),
    comparison(gameRows(g, c), (g.close ? "Closing line" : "First seen") + " · absolute errors in points"));
}

export default function render(root, D) {
  const day = D.meta.today;
  const todays = D.picks.filter((p) => p.date === day);
  const season = summarize(D.picks);
  viewHead(root, "Today", longDate(day));

  root.append(h("div", { class: "tiles" },
    tile("Plays today", String(todays.length), todays.length ? todays.map((p) => p.market).filter((v, i, a) => a.indexOf(v) === i).join(" + ") : "nothing cleared the bar"),
    tile("Units at risk", todays.reduce((a, p) => a + p.units, 0) + "u"),
    tile("Season record", `${season.w}-${season.l}${season.p ? "-" + season.p : ""}`, season.winPct == null ? "no graded picks yet" : fmt.pct(season.winPct) + " wins"),
    tile("Season units", fmt.units(season.profit), season.roi == null ? "" : fmt.pct(season.roi) + " ROI", tone(season.profit)),
    tile("Avg closing-line value", season.clv == null ? "—" : fmt.signed(season.clv, 2) + " pts", "price vs final line", tone(season.clv))));

  const gamesById = Object.fromEntries(D.games.filter((g) => g.date === day).map((g) => [g.id, g]));
  if (todays.length) {
    root.append(h("div", { class: "picks" }, todays.map((p) => pickCard(p, gamesById[p.game_id], D))));
  } else if (D.meta.picks_paused) {
    root.append(h("div", { class: "empty" },
      h("p", { text: "Picks are paused until a paper-traded rule earns real money. The slate below still shows the model's numbers for every game." }),
      (D.shadow?.rules || []).length || (D.shadow?.picks || []).length ? paperLine(D) : null));
  } else {
    root.append(empty("No plays today. The model only bets when its edge clears the vig after being shrunk toward the market — most days that's a handful of games, some days none."));
  }

  const slate = D.games.filter((g) => g.date === day);
  const draw = () => {
    const q = state.q.toLowerCase();
    let rows = slate.filter((g) => !q || g.home.toLowerCase().includes(q) || g.away.toLowerCase().includes(q));
    if (state.slate === "lined") rows = rows.filter((g) => (g.close || g.first || {}).home_spread != null);
    const gapOf = (g) => { const c = g.close || g.first || {}; return !Number.isFinite(c.home_spread) || !Number.isFinite(g.model.home_line) ? -1 : Math.abs(g.model.home_line - c.home_spread); };
    rows.sort(state.slate === "gaps" ? (a, b) => gapOf(b) - gapOf(a) : (a, b) => a.tipoff.localeCompare(b.tipoff));
    list.replaceChildren(...(rows.length ? rows.map((g) => slateRow(g, D)) : [empty("No games match.")]));
  };
  const list = h("div", { class: "slate" });
  const search = h("input", { class: "input", type: "search", placeholder: "Search team…", value: state.q });
  search.addEventListener("input", () => { state.q = search.value; draw(); });
  const segWrap = h("span");
  const drawSeg = () => segWrap.replaceChildren(segmented([["lined", "Has line"], ["gaps", "Biggest gaps"], ["all", "All games"]], state.slate, (v) => { state.slate = v; drawSeg(); draw(); }));
  drawSeg();
  const stories = trends(D.games, day);
  root.append(h("div", { class: stories.length ? "sheet" : "sheet solo" },
    card(`Full slate · ${slate.length} ${D.sport.league} games`, "Home-team lines. Model line vs DraftKings; bar shows the gap. Click a game to compare the teams.",
      h("div", { class: "filters" }, segWrap, search), list), stories.length ? notebook(stories) : null));
  draw();
}
