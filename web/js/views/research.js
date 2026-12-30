import { h, fmt, card, empty, tile, segmented } from "../util.js";
import { barChart } from "../charts.js";
import { viewHead } from "../app.js";
import { words } from "../terms.js";
import { luck } from "../viz/luck.js";

// The 95% range of a win rate (Wilson). The plain formula, p ± 1.96 standard errors, says 0 wins in 3 is certain.
const range = (p, n, z2 = 1.96 ** 2) => {
  const mid = (p + z2 / (2 * n)) / (1 + z2 / n), half = Math.sqrt((z2 * p * (1 - p)) / n + (z2 / (2 * n)) ** 2) / (1 + z2 / n);
  return [Math.max(0, mid - half), Math.min(1, mid + half)];
};

function bucketChart(el, buckets) {
  barChart(el, {
    bars: buckets.map((b) => ({ b, ci: b.n ? range(b.win_pct, b.n) : [null, null] })).map(({ b, ci }) => ({
      label: b.bucket.replace(" pts", ""), value: b.win_pct, lo: ci[0], hi: ci[1],
      tipRows: [{ value: fmt.pct(b.win_pct) }, { value: `${b.n} games`, label: b.bucket }, { value: "Avg CLV " + fmt.signed(b.clv, 2) }],
    })),
    ref: 0.524, refLabel: "break-even 52.4%", yFormat: (v) => fmt.pct(v, 0), domain: [0, 1],
  });
}

// ---- Positive outliers: R&D's curated board (quant/research/outliers.json) ----------
const BREAK_EVEN = 110 / 210;
const LABEL_TEXT = {
  HOLDS: "Beat 52.4% and its side's base rate on the holdout",
  BASE: "Beat 52.4% only because that side won more that season",
  FADES: "At or under 52.4% on the holdout",
  THIN: "Beat 52.4%, but on under 200 holdout bets, the least the lab trusts",
};
const LABEL_NAME = { HOLDS: "Held up", BASE: "Side ran hot", FADES: "Faded", THIN: "Too few bets" };
// The scanner called 100 bets enough. The lab's bar is 200 (lab/CLAUDE.md), so the page holds every row to it.
const enough = (label, n) => (label === "HOLDS" && n < 200 ? "THIN" : label);
// The desk's own shorthand inside rule names, in plainer words.
const plain = (t) => t.replace(/3P-luck \/ four-factor( \/ totals)? terms/g, (_, x) => `shooting-luck and four-factor parts${x ? " and the totals part" : ""}`).replace(/^Edge (spread|total) side/, "Edge model's $1 side");
const count = (n) => (n == null ? "—" : Number(n).toLocaleString("en-US"));

// Explore (hollow) to holdout (filled) on a shared win% axis, with break-even marked.
function dumbbell(r, [lo, hi]) {
  const at = (v) => `${(100 * (Math.min(hi, Math.max(lo, v)) - lo)) / (hi - lo)}%`;
  const a = r.explore.win, b = r.holdout.win;
  const box = h("div", { class: "db " + r.market, "aria-hidden": "true" },
    h("i", { class: "db-ref", style: `left:${at(BREAK_EVEN)}` }));
  if (a != null && b != null) box.append(h("i", { class: "db-link", style: `left:${at(Math.min(a, b))};right:calc(100% - ${at(Math.max(a, b))})` }));
  if (a != null) box.append(h("i", { class: "db-ex", style: `left:${at(a)}` }));
  if (b != null) box.append(h("i", { class: "db-ho " + (b > BREAK_EVEN ? "up" : "down"), style: `left:${at(b)}` }));
  return box;
}

function outlierRow(r, domain) {
  const era = r.era;
  const k = (text) => h("span", { class: "k", text });
  const kv = (pairs) => h("dl", {}, pairs.filter(([, v]) => v).flatMap(([t, v]) => [h("dt", { text: t }), h("dd", { text: v })]));
  return h("details", { class: "ol-row" },
    h("summary", {},
      h("div", { class: "ol-rule" },
        h("b", { text: plain(r.rule) }),
        h("small", {},
          h("span", { class: "chip" + (r.market === "total" ? " total" : ""), text: r.market === "total" ? "Total" : "Spread" }),
          ` at the ${r.line === "open" ? "opener" : "close"} · ${r.split}${r.both_splits ? " · held on both splits" : ""}`)),
      h("div", { class: "ol-dot" }, dumbbell(r, domain),
        h("span", { class: "num", text: `${fmt.pct(r.explore.win)} → ${fmt.pct(r.holdout.win)}` })),
      h("div", { class: "ol-n num" }, k("Test bets"), count(r.holdout.n)),
      h("div", { class: "ol-roi num" + (r.roi > 0 ? " tone-up" : r.roi < 0 ? " tone-down" : "") }, k("ROI"), fmt.signed(r.roi == null ? null : r.roi * 100, 1) + (r.roi == null ? "" : "%")),
      h("div", { class: "ol-label" }, h("span", { class: "label-chip " + r.label, title: LABEL_TEXT[r.label] || "", text: LABEL_NAME[r.label] || r.label }))),
    h("div", { class: "ol-more" },
      r.note ? h("p", { text: r.note }) : null,
      kv([
        ["Explore", `${fmt.pct(r.explore.win)} over ${count(r.explore.n)} bets`],
        ["Holdout", `${fmt.pct(r.holdout.win)} over ${count(r.holdout.n)} bets, ROI ${r.roi == null ? "—" : fmt.signed(r.roi * 100, 1) + "%"} at the book's prices`],
        ["Label", `${LABEL_NAME[r.label] || r.label}: ${LABEL_TEXT[r.label] || ""}`],
        ["Era check", era ? `${era.what}: ${era.explore == null ? "" : fmt.pct(era.explore) + " → "}${fmt.pct(era.holdout)} over ${count(era.n)} bets, ${(LABEL_NAME[enough(era.label, era.n)] || era.label).toLowerCase()}${era.same_side === false ? " (picked the other side)" : ""}` : r.era_note],
        ["q (false-discovery)", r.q == null ? null : r.q.toFixed(2)],
        ["Scanner rule", r.code],
        ["Source", r.source],
      ])));
}

function outlierBoard(root, D) {
  const O = D.outliers, rows = (O?.rows || []).map((r) => ({ ...r, label: enough(r.label, r.holdout.n) }));
  if (!rows.length) return; // a desk whose board was never published has nothing to say here
  const wrap = h("div");
  root.append(card("Positive outliers",
    "Every rule that beat break-even where it was found, then again on games it never saw. Announced however odd, labeled honestly. Tap a row for the details.", wrap));
  const odds = (O.noise || []).reduce((a, t) => ({ found: a.found + t.outliers, held: a.held + t.holds, chance: a.chance + t.expected }), { found: 0, held: 0, chance: 0 });
  wrap.append(h("p", { class: "note ol-caveat" },
    h("strong", { text: "Break-even is 52.4% at −110. " }),
    "Overall, no more of these survived than chance alone would give, so each row is a lead to watch, not an edge. ",
    D.meta.picks_paused ? "Picks stay paused." : "None of these is staked."));
  if (odds.found) {
    wrap.append(h("p", { class: "small muted", text: `From the scanner: ${count(odds.found)} rules beat break-even on explore, ${count(odds.held)} held on the holdout, and about ${count(Math.round(odds.chance))} would hold by luck alone. Updated ${O.updated || "—"}.` }));
  }
  let market = "all", label = "all", few = innerWidth < 700 ? 6 : 12;
  const labels = ["HOLDS", "BASE", "THIN", "FADES"].filter((l) => rows.some((r) => r.label === l));
  const filters = h("div", { class: "filters" });
  const list = h("div", { class: "ol-list" });
  const wins = rows.flatMap((r) => [r.explore.win, r.holdout.win]).filter((v) => v != null);
  const domain = [Math.min(0.5, Math.floor(Math.min(...wins) * 20) / 20), Math.max(0.6, Math.ceil(Math.max(...wins) * 20) / 20)];
  const ticks = [];
  for (let t = domain[0]; t <= domain[1] + 1e-9; t += 0.05) ticks.push(t);
  const draw = () => {
    filters.replaceChildren(
      segmented([["all", "All markets"], ["spread", "Spreads"], ["total", "Totals"]], market, (v) => { market = v; draw(); }),
      labels.length > 1 ? segmented([["all", "All labels"], ...labels.map((l) => [l, LABEL_NAME[l]])], label, (v) => { label = v; draw(); }) : null);
    const shown = rows.filter((r) => (market === "all" || r.market === market) && (label === "all" || r.label === label))
      .sort((a, b) => (a.holdout.n < 200) - (b.holdout.n < 200) || (b.holdout.win ?? -1) - (a.holdout.win ?? -1) || (b.holdout.n || 0) - (a.holdout.n || 0));
    const at = (v) => `${(100 * (v - domain[0])) / (domain[1] - domain[0])}%`;
    list.replaceChildren(
      h("div", { class: "ol-head", "aria-hidden": "true" },
        h("span", { class: "ol-rule", text: `Rule · ${shown.length} of ${rows.length}, 200+ test bets first, then best holdout` }),
        h("span", { class: "ol-dot" },
          h("span", { class: "ol-axis" }, ticks.map((t) => h("i", { style: `left:${at(t)}`, text: fmt.pct(t, 0) })))),
        h("span", { class: "ol-n", text: "Test bets" }), h("span", { class: "ol-roi", text: "ROI" }), h("span", { class: "ol-label", text: "Label" })),
      ...(shown.length ? shown.slice(0, few).map((r) => outlierRow(r, domain)) : [empty("No outliers match these filters.")]),
      ...(shown.length > few ? [h("button", { type: "button", class: "btn more", text: `Show all ${shown.length}`, onclick: () => { few = Infinity; draw(); } })] : []));
  };
  draw();
  wrap.append(filters,
    h("div", { class: "legend ol-legend" },
      h("span", {}, h("i", { class: "dot-ex" }), "Explore win %"),
      h("span", {}, h("i", { class: "dot-ho up" }), "Holdout, beat break-even"),
      h("span", {}, h("i", { class: "dot-ho down" }), "Holdout, fell short"),
      h("span", {}, h("i", { class: "ref" }), "52.4% break-even")),
    list);
}

export default function render(root, D) {
  const R = D.research;
  viewHead(root, "Research", "The analytics desk: studies over every saved game, not just our picks.",
    h("a", { class: "btn", href: "data/quant.db", download: "quant.db", title: "SQLite: open in R (RSQLite), Python, DuckDB or any SQL client", text: "Download SQL warehouse" }));
  root.append(words("clv", "roi", "holdout", "opener", "interval", "edge"));
  root.append(luck());
  outlierBoard(root, D);
  root.append(h("div", { style: "height:20px" }));
  const flow = (title, steps) => h("section", { class: "flow" },
    h("h3", { text: title }), h("ol", {}, steps.map(([heading, text]) =>
      h("li", {}, h("strong", { text: heading }), h("span", { text })))));
  root.append(h("details", { class: "maps", open: innerWidth >= 700 },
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
  // Archived results from the NCAAB desk's lab/studies/march.py, independent of the live sample.
  if (D.sport.id === "ncaab") root.append(h("details", { class: "maps" },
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
    root.append(empty(`The research dataset fills up as games finish. Each day adds every ${D.sport.league} game with its model numbers, lines and final score. Expect something meaningful after a few hundred games, a few weeks into collecting.`));
    return;
  }
  const b = R.bias;
  root.append(h("div", { class: "note", style: "margin-bottom:16px" },
    `${R.games} games over ${R.dates.length} days. ${R.games < 300 ? "Under 300 games, treat every number here as noise. " : ""}The thin lines on the bars show how unsure each one still is.`));
  root.append(h("div", { class: "tiles" },
    tile("Home teams, against our number", fmt.signed(b.margin_vs_model_home_games) + " pts", "Near zero means we rate home court right"),
    tile("Points scored, against our total", fmt.signed(b.total_vs_model) + " pts", "Near zero means our totals aren't too high or low"),
    tile("How far a spread misses", fmt.num(b.spread_sigma_observed) + " pts", `Typical game. We assume ${b.spread_sigma_config}`),
    tile("How far a total misses", fmt.num(b.total_sigma_observed) + " pts", `Typical game. We assume ${b.total_sigma_config}`),
    ...[["Spread gaps that were real", R.weight_spread], ["Total gaps that were real", R.weight_total]].map(([name, w]) =>
      tile(name, R.games < 300 || w.best == null ? "Too early" : fmt.pct(w.best, 0), R.games < 300 || w.best == null ? "Needs 300 games" : `We act on ${fmt.pct(w.config, 0)} of a gap`))));

  const sEl = h("div"), tEl = h("div");
  root.append(h("div", { class: "grid plots" },
    card("Spreads: does a bigger gap win more?", "Side the model prefers at the first line we saw, bucketed by how far apart model and market were.", sEl),
    card("Totals: does a bigger gap win more?", "Same idea for over/under.", tEl)));
  root.append(h("div", { style: "height:16px" }), h("details", { class: "maps" }, h("summary", { text: "How to read these" }), h("div", { class: "steps" },
    [["Does a bigger gap win more?", "If the model knows something the market doesn't, bars should rise from left to right and clear the break-even line. Flat bars at about 50% mean the market already has it priced in."],
     ["Closing-line value", "If the line tends to move toward the model's side after we see it, the model is spotting what sharp money spots. This shows up long before the win-loss record means anything."],
     ["Gaps that were real", "When we and DraftKings differ, the share of the difference that showed up in the final score. Near 0%: our ratings add nothing the market lacks. Far above what we act on: we're being too timid."],
     ["Next studies", h("a", { href: `https://github.com/cwernimont/${D.sport.repo}/issues?q=is%3Aopen+label%3Astudy`, target: "_blank", rel: "noopener", text: "The open studies, and what each is waiting for" })],
    ].map(([t, d], i) => h("div", { class: "step-item" }, h("div", { class: "n", text: String(i + 1) }), h("div", {}, h("h4", { text: t }), h("p", {}, d)))))));
  requestAnimationFrame(() => { bucketChart(sEl, R.spread_buckets); bucketChart(tEl, R.total_buckets); });
}
