import { h, fmt, tile, tone, summarize, card, empty, shortDate } from "../util.js";
import { lineChart, barChart, histogram } from "../charts.js";
import { viewHead } from "../app.js";
import { filterRow, inRange } from "../filters.js";
import { book, pausedPanel } from "../rules.js";

const state = { range: "season", market: "all" };
const css = (n) => `var(${n})`;

function cumulative(picks) {
  let run = 0;
  const byDay = new Map();
  for (const p of [...picks].sort((a, b) => a.date.localeCompare(b.date))) {
    run += p.profit || 0;
    byDay.set(p.date, run);
  }
  return [...byDay].map(([d, y]) => ({ x: Date.parse(d + "T12:00:00Z"), y }));
}

function weekKey(day) {
  const d = new Date(day + "T12:00:00Z");
  d.setUTCDate(d.getUTCDate() - ((d.getUTCDay() + 6) % 7)); // Monday
  return d.toISOString().slice(0, 10);
}

export default function render(root, D) {
  if (D.meta.picks_paused && !D.picks.length) {
    viewHead(root, "Performance", "How the real-money picks have done, once there are some.");
    root.append(pausedPanel(D, "Nothing staked yet, on purpose"));
    const paper = book(D.shadow?.picks || [], D.meta.today).graded.map((p) => ({ ...p, units: 1 })), lineEl = h("div"), dayEl = h("div");
    const colors = { spread: css("--series-1"), total: css("--series-2") };
    const series = ["spread", "total"].map((m) => ({ name: m === "spread" ? "Spread bets" : "Total bets", color: colors[m], points: cumulative(paper.filter((p) => p.market === m)) })).filter((x) => x.points.length);
    for (const x of series) x.points.unshift({ x: x.points[0].x - 86400000, y: 0 }); // everyone starts at zero
    if (!series.length) return;
    const days = new Map();
    for (const p of paper) days.set(p.date, [...(days.get(p.date) || []), p]);
    root.append(h("div", { class: "grid plots", style: "margin-top:16px" },
      card("The paper bankroll", "Running paper units, one a bet. Rules overlap on the same games, so swings look bigger than they are.", lineEl,
        h("div", { class: "legend" }, series.map((x) => h("span", {}, h("i", { style: `background:${x.color}` }), x.name)))),
      card("Night by night", "Paper units won or lost each night.", dayEl)));
    root.append(h("div", { style: "height:16px" }), card("By market", null, marketTable(paper)));
    return requestAnimationFrame(() => {
      lineChart(lineEl, { series, yFormat: (v) => fmt.units(v), xFormat: (v) => shortDate(new Date(v).toISOString().slice(0, 10)) });
      barChart(dayEl, { bars: [...days].sort().slice(-21).map(([d, ps]) => { const u = ps.reduce((a, p) => a + (p.profit || 0), 0); return { label: shortDate(d), value: u, tipRows: [{ value: fmt.units(u) }, { value: `${ps.length} bets`, label: shortDate(d) }] }; }), yFormat: (v) => fmt.units(v), color: css("--ink-3") });
    });
  }
  const draw = () => {
    root.replaceChildren();
    viewHead(root, "Performance", "How the picks have actually done. Filters scope everything on this page.");
    root.append(filterRow(state, draw));
    const picks = D.picks.filter((p) => inRange(p.date, state.range, D.meta.today) && (state.market === "all" || p.market === state.market));
    const graded = picks.filter((p) => ["W", "L", "P"].includes(p.result));
    const s = summarize(picks);
    root.append(h("div", { class: "tiles" },
      tile("Record", `${s.w}-${s.l}${s.p ? "-" + s.p : ""}`, `${picks.length - graded.length} pending`),
      tile("Win rate", fmt.pct(s.winPct), "52.4% breaks even at -110"),
      tile("Units", fmt.units(s.profit), `${fmt.num(s.risked)}u risked`, tone(s.profit)),
      tile("ROI", fmt.pct(s.roi), "profit ÷ units risked", tone(s.roi)),
      tile("Avg CLV", s.clv == null ? "—" : fmt.signed(s.clv, 2) + " pts", "vs closing line", tone(s.clv))));

    if (!graded.length) {
      root.append(empty("No graded picks in this range yet. Results land with the hourly update after a game ends."));
      return;
    }

    const markets = state.market === "all" ? ["spread", "total"] : [state.market];
    const colors = { spread: css("--series-1"), total: css("--series-2") };
    const series = markets.map((m) => ({ name: m === "spread" ? "Spreads" : "Totals", color: colors[m], points: cumulative(graded.filter((p) => p.market === m)) }))
      .filter((se) => se.points.length);
    const lineEl = h("div");
    const legend = series.length > 1 ? h("div", { class: "legend" }, series.map((se) => h("span", {}, h("i", { style: `background:${se.color}` }), se.name))) : null;

    const weeks = new Map();
    for (const p of graded) weeks.set(weekKey(p.date), (weeks.get(weekKey(p.date)) || 0) + (p.profit || 0));
    const weekEl = h("div");

    const buckets = [[0.03, 0.05], [0.05, 0.08], [0.08, 0.12], [0.12, 1]];
    const bucketEl = h("div");
    const clvEl = h("div");
    const clvs = graded.map((p) => p.clv).filter((x) => x != null);

    root.append(
      card("Cumulative units", "Running profit by market, one point per day.", lineEl, legend),
      h("div", { class: "grid plots", style: "margin-top:16px" },
        card("Units by week", "Weekly profit and loss.", weekEl),
        card("Win rate by expected value", "Do the picks the model likes most actually win more? Whiskers: 95% range.", bucketEl),
        card("Closing-line value", "Points each pick beat (right) or lost to (left) the final line.", clvs.length ? clvEl : empty("No closing lines captured yet.")),
        card("By market", null, marketTable(picks))));

    requestAnimationFrame(() => {
      lineChart(lineEl, { series, yFormat: (v) => fmt.units(v), xFormat: (v) => shortDate(new Date(v).toISOString().slice(0, 10)) });
      barChart(weekEl, {
        bars: [...weeks].sort().map(([wk, u]) => ({ label: shortDate(wk), value: u, tipRows: [{ value: fmt.units(u) }, { value: "Week of " + shortDate(wk) }] })),
        yFormat: (v) => fmt.units(v),
      });
      barChart(bucketEl, {
        bars: buckets.map(([lo, hi]) => {
          const xs = graded.filter((p) => p.ev >= lo && p.ev < hi && p.result !== "P");
          const w = xs.filter((p) => p.result === "W").length, n = xs.length;
          const r = n ? w / n : null, ci = n ? 1.96 * Math.sqrt((r * (1 - r)) / n) : null;
          const label = hi >= 1 ? `${lo * 100}%+` : `${lo * 100}–${hi * 100}%`;
          return { label, value: r, lo: r == null ? null : Math.max(0, r - ci), hi: r == null ? null : Math.min(1, r + ci),
            tipRows: [{ value: fmt.pct(r) }, { value: `${w}-${n - w}`, label: `EV ${label}` }] };
        }),
        ref: 0.524, refLabel: "breakeven", yFormat: (v) => fmt.pct(v, 0), domain: [0, 1],
      });
      if (clvs.length) histogram(clvEl, { values: clvs, binWidth: 0.5, xFormat: (v) => fmt.signed(v, 1), label: "picks" });
    });
  };
  draw();
}

function marketTable(picks) {
  const rows = ["spread", "total"].map((m) => [m, summarize(picks.filter((p) => p.market === m))]);
  return h("table", { class: "data" },
    h("thead", {}, h("tr", {}, ["Market", "Record", "Units", "ROI", "CLV"].map((c, i) => h("th", { class: i ? "r" : "", text: c })))),
    h("tbody", {}, rows.map(([m, s]) => h("tr", {},
      h("td", { text: m === "spread" ? "Spreads" : "Totals" }),
      h("td", { class: "r", text: `${s.w}-${s.l}-${s.p}` }),
      h("td", { class: "r", text: fmt.units(s.profit) }),
      h("td", { class: "r", text: fmt.pct(s.roi) }),
      h("td", { class: "r", text: fmt.signed(s.clv, 2) })))));
}
