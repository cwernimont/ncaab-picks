import { h, fmt, card, empty, tile } from "../util.js";
import { barChart } from "../charts.js";
import { viewHead } from "../app.js";

function bucketChart(el, buckets) {
  barChart(el, {
    bars: buckets.map((b) => ({
      label: b.bucket.replace(" pts", ""), value: b.win_pct,
      lo: b.win_pct == null ? null : Math.max(0, b.win_pct - b.ci), hi: b.win_pct == null ? null : Math.min(1, b.win_pct + b.ci),
      tipRows: [{ value: fmt.pct(b.win_pct) }, { value: `${b.n} games`, label: b.bucket }, { value: "Avg CLV " + fmt.signed(b.clv, 2) }],
    })),
    ref: 0.524, refLabel: "breakeven 52.4%", yFormat: (v) => fmt.pct(v, 0), domain: [0.2, 0.8],
  });
}

export default function render(root, D) {
  const R = D.research;
  viewHead(root, "Research", "The analytics desk: studies over every saved game, not just our picks.",
    h("a", { class: "btn", href: "data/quant.db", download: "quant.db", title: "SQLite: open in R (RSQLite), Python, DuckDB or any SQL client", text: "Download SQL warehouse" }));
  const flow = (title, steps) => h("section", { class: "flow" },
    h("h3", { text: title }), h("ol", {}, steps.map(([heading, text]) =>
      h("li", {}, h("strong", { text: heading }), h("span", { text })))));
  root.append(h("details", { class: "maps", open: true },
    h("summary", { text: "Inside the model" }),
    flow("How a projection becomes a decision", [
      ["Rate teams", "Adjust scoring and pace for opposition."],
      ["Project", "Combine pace, efficiency and venue."],
      ["Compare", "Calibrate the slate and shrink gaps toward market lines."],
      ["Screen", D.meta.picks_paused ? "Picks paused. Projections remain available." : "Check price, expected value, gap limits and exposure before logging a play."],
    ]),
    flow("How the records connect", [
      ["Box scores", "Scores and possessions inform team ratings."],
      ["Game log", "Each matchup links projections with available lines."],
      ["Pick ledger", "Date and game ID link a selection to its game, if one exists."],
      ["Evaluation", "Final scores grade picks. Closing lines measure price movement."],
    ])));
  // Archived results from lab/studies/march.py, independent of the live sample.
  root.append(h("details", { class: "maps" },
    h("summary", { text: "NCAA tournament · five historical tests" }),
    h("p", { text: "ESPN marked all 189 games neutral from the round of 64 onward. Records are wins and losses at the closing line. Every sample is too small to guide picks." }),
    flow("2022 and 2023 combined / 2026 holdout", [
      ["Round of 64 · under", "40–24 (n=64) / 13–19 (n=32)"],
      ["Round of 32 · fade spread movement", "No openers (n=0) / 4–8 (n=12). Excludes unchanged lines."],
      ["Elite Eight · favorites seeded 2–4", "2–2 (n=4) / 1–0 (n=1). Seeds only group past results."],
      ["Final Four · favorite", "2–2 (n=4) / 0–2 (n=2)"],
      ["Title game · favorite", "1–1 (n=2) / 0–1 (n=1)"],
    ])));
  if (!R || !R.games) {
    root.append(empty("The research dataset fills up as games finish. Each day adds every D1 game with its model numbers, lines and final score. Expect something meaningful after a few hundred games, a few weeks into collecting."));
    return;
  }
  const b = R.bias;
  root.append(h("div", { class: "note", style: "margin-bottom:16px" },
    `${R.games} games over ${R.dates.length} days. Under ~300 games, treat every number here as noise. The whiskers show how wide the uncertainty still is.`));
  root.append(h("div", { class: "tiles" },
    tile("Home margin vs model", fmt.signed(b.margin_vs_model_home_games) + " pts", "≈0 means home court is set right"),
    tile("Total vs model", fmt.signed(b.total_vs_model) + " pts", "≈0 means pace/efficiency scale is right"),
    tile("Spread σ observed", fmt.num(b.spread_sigma_observed), `config ${b.spread_sigma_config}`),
    tile("Total σ observed", fmt.num(b.total_sigma_observed), `config ${b.total_sigma_config}`),
    tile("Best-fit model weight", R.weight_spread.best == null ? "—" : R.weight_spread.best.toFixed(2), R.weight_spread.best == null ? "needs 30+ games" : `spreads · using ${R.weight_spread.config}`),
    tile("Best-fit weight, totals", R.weight_total.best == null ? "—" : R.weight_total.best.toFixed(2), R.weight_total.best == null ? "needs 30+ games" : `using ${R.weight_total.config}`)));

  const sEl = h("div"), tEl = h("div");
  root.append(h("div", { class: "grid plots" },
    card("Spreads: does a bigger gap win more?", "Side the model prefers at the first line we saw, bucketed by how far apart model and market were.", sEl),
    card("Totals: does a bigger gap win more?", "Same idea for over/under.", tEl)));
  root.append(h("div", { style: "height:16px" }), card("How to read this", null, h("div", { class: "steps" },
    [["Edge buckets", "If the model knows something the market doesn't, bars should rise from left to right and clear the breakeven line. Flat bars at about 50% mean the market already has it priced in."],
     ["Closing-line value", "If the line tends to move toward the model's side after we see it, the model is spotting what sharp money spots. This shows up long before the win-loss record means anything."],
     ["Best-fit weight", "The share of a model-vs-market gap that has actually been real so far. Near 0: our ratings add nothing the market lacks. Higher than the current setting: we're being too timid."],
     ["Next studies", "Tempo mismatches on totals, early-season vs conference play, line movement direction, and rest/travel. See the open GitHub issues."],
    ].map(([t, d], i) => h("div", { class: "step-item" }, h("div", { class: "n", text: String(i + 1) }), h("div", {}, h("h4", { text: t }), h("p", { text: d })))))));
  requestAnimationFrame(() => { bucketChart(sEl, R.spread_buckets); bucketChart(tEl, R.total_buckets); });
}
