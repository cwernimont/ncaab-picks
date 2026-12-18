import { h, fmt, tile, tone, summarize, card, empty, tipTime, longDate, segmented, payout } from "../util.js";
import { viewHead } from "../app.js";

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
      h("div", { class: "pick-game", text: `${p.away} at ${p.home}` })),
    h("div", { class: "pick-viz" },
      numberLine(p.model_line, p.line, isTotal),
      p.close_line != null && p.clv != null &&
        (game?.result || ["STATUS_IN_PROGRESS", "STATUS_HALFTIME", "STATUS_FINAL"].includes(game?.status))
        ? h("div", { class: "viz-label" },
            h("span", { text: "Last pre-tip " + (isTotal ? p.close_line : fmt.line(p.close_line)) }),
            h("b", { text: "CLV " + fmt.signed(p.clv) + " pts" }))
        : null,
      probTrack(p.prob, p.price),
      openSide != null && openSide !== p.line
        ? h("div", { class: "small muted", text: `Line moved ${isTotal ? openSide : fmt.line(openSide)} → ${isTotal ? p.line : fmt.line(p.line)} since open` })
        : null),
    h("div", { class: "stats-row" },
      h("div", {}, h("span", { text: "EV" }), h("b", { text: fmt.pct(p.ev) })),
      h("div", {}, h("span", { text: "Raw edge" }), h("b", { text: fmt.num(p.raw_edge) })),
      h("div", {}, h("span", { text: "Stake" }), h("b", { text: p.units + "u" })),
      h("div", {}, h("span", { text: "Result" }), h("b", { text: p.result === "pending" ? "—" : p.result }))),
    h("div", { class: "pick-actions" },
      h("a", { href: "#matchup?" + new URLSearchParams({ away, home, neutral: p.neutral ? 1 : 0 }), text: "Compare teams" }),
      h("a", { href: "#games?id=" + p.game_id, text: "Game detail" })));
}

function slateRow(g, D) {
  const c = g.close || g.first || {};
  const model = g.model.home_line; // home-perspective fair line
  const gap = c.home_spread == null ? null : model - c.home_spread;
  const w = gap == null ? 0 : Math.min(50, (Math.abs(gap) / 10) * 50);
  return h("div", {
    class: "game-row", role: "button", tabindex: 0,
    onclick: () => D.go("matchup", { away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 }),
  },
    h("div", { class: "teams" }, `${g.away} at ${g.home}`,
      h("small", { text: (g.result ? `Final ${g.result.away_score}-${g.result.home_score}` : tipTime(g.tipoff)) + (g.neutral ? " · neutral" : "") })),
    h("div", { class: "small num hide-sm" }, h("div", { class: "muted", text: "Model / Market" }),
      `${fmt.line(+model.toFixed(1))} / ${fmt.line(c.home_spread)}`),
    h("div", { class: "hide-sm" }, h("div", { class: "small muted", text: gap == null ? "No line" : `Gap ${fmt.num(Math.abs(gap))}` }),
      h("div", { class: "gap-bar" }, gap == null ? null : h("i", { style: gap < 0 ? `right:50%;width:${w}%` : `left:50%;width:${w}%` }))),
    h("div", { class: "small num", style: "text-align:right" }, h("div", { class: "muted", text: "Total" }),
      `${g.model.total.toFixed(0)} / ${c.total ?? "—"}`));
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
    tile("Avg closing-line value", season.clv == null ? "—" : fmt.signed(season.clv, 2) + " pts", "beating the close = real edge", tone(season.clv))));

  const gamesById = Object.fromEntries(D.games.filter((g) => g.date === day).map((g) => [g.id, g]));
  if (todays.length) {
    root.append(h("div", { class: "picks" }, todays.map((p) => pickCard(p, gamesById[p.game_id], D))));
  } else if (D.meta.picks_paused) {
    root.append(empty("Picks are paused. A two-season backtest found the model has no edge over the closing line yet, so it isn't betting. The slate below still shows its numbers for every game while the research desk looks for an edge."));
  } else {
    root.append(empty("No plays today. The model only bets when its edge clears the vig after being shrunk toward the market — most days that's a handful of games, some days none."));
  }

  const slate = D.games.filter((g) => g.date === day);
  const draw = () => {
    const q = state.q.toLowerCase();
    let rows = slate.filter((g) => !q || g.home.toLowerCase().includes(q) || g.away.toLowerCase().includes(q));
    if (state.slate === "lined") rows = rows.filter((g) => (g.close || g.first || {}).home_spread != null);
    const gapOf = (g) => { const c = g.close || g.first || {}; return c.home_spread == null ? -1 : Math.abs(g.model.home_line - c.home_spread); };
    rows.sort(state.slate === "gaps" ? (a, b) => gapOf(b) - gapOf(a) : (a, b) => a.tipoff.localeCompare(b.tipoff));
    list.replaceChildren(...(rows.length ? rows.map((g) => slateRow(g, D)) : [empty("No games match.")]));
  };
  const list = h("div", { class: "slate" });
  const search = h("input", { class: "input", type: "search", placeholder: "Search team…", value: state.q });
  search.addEventListener("input", () => { state.q = search.value; draw(); });
  const segWrap = h("span");
  const drawSeg = () => segWrap.replaceChildren(segmented([["lined", "Has line"], ["gaps", "Biggest gaps"], ["all", "All games"]], state.slate, (v) => { state.slate = v; drawSeg(); draw(); }));
  drawSeg();
  root.append(h("div", { style: "height:24px" }),
    card(`Full slate · ${slate.length} D1 games`, "Home-team lines. Model line vs DraftKings; bar shows the gap. Click a game to compare the teams.",
      h("div", { class: "filters" }, segWrap, search), list));
  draw();
}
