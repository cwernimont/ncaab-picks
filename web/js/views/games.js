import { finalScore, gameRows, gameTip } from "../comparison.js";
import { h, fmt, card, empty, shortDate, tipTime } from "../util.js";
import { scatter, histogram } from "../charts.js";
import { filterRow, inRange } from "../filters.js";
import { crest } from "../crest.js";
import { played, phase, scoreOf } from "../score.js";
import { replay } from "../viz/replay.js";
import { gameDrill, sortableTable } from "./drill.js";

const state = { range: "30", status: "all", q: "", measure: 0, charts: false };

export default function render(root, D, params) {
  const picksByGame = new Map(D.picks.map((p) => [p.date + ":" + p.game_id, p]));
  const all = D.games.map(played), openGame = (g) => D.go("matchup", { game: g.id, away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 });
  const ride = replay(D, openGame), rest = h("div");
  if (!params.id) root.append(ride);
  root.append(rest);
  const draw = () => {
    const root = rest;
    root.replaceChildren();
    if (params.id) {
      const g = [...all].reverse().find((x) => String(x.id) === params.id);
      if (g) root.append(card(`${g.away} at ${g.home}`, `${shortDate(g.date)} · ${tipTime(g.tipoff)}`, gameDrill(g, picksByGame.get(g.date + ":" + g.id), D)),
        h("div", { style: "height:16px" }));
    }
    root.append(filterRow(state, draw, { markets: false, statuses: true, search: true }));
    const q = state.q.toLowerCase();
    const rows = all.filter((g) => inRange(g.date, state.range, D.meta.today)
      && (!q || g.home.toLowerCase().includes(q) || g.away.toLowerCase().includes(q))
      && (state.status === "all" || (state.status === "final" ? g.result : state.status === "upcoming" ? !g.result : (g.close || {}).home_spread != null)));
    if (!rows.length) return root.append(empty("No games match these filters."));

    const lined = rows.filter(g => Number.isFinite(g.close?.home_spread) && Number.isFinite(g.model?.home_line));
    const finals = rows.filter(g => finalScore(g.result));
    const margins = finals.filter(g => Number.isFinite(g.model?.home_line));
    const totals = finals.filter(g => [g.model?.total, g.result.home_score, g.result.away_score].every(Number.isFinite));
    const totalEl = h("div"), errorEl = h("div");
    const scatterEl = h("div"), residEl = h("div");
    const plots = h("details", { class: "fold-more plots-fold", open: state.charts }, h("summary", { text: `How good is the model? ${totals.length ? "Four" : "Two"} charts` }));
    plots.append(h("div", { class: "grid plots" },
      card("Model vs market spread", `${lined.length} games with a line. On the diagonal = agreement; far off it = a big disagreement.`, lined.length ? scatterEl : empty("No lines in range."),
        lined.length ? h("div", { class: "legend" },
          h("span", {}, h("i", { class: "box", style: "background:var(--series-1);opacity:.6" }), "Game"),
          h("span", {}, h("i", { class: "box", style: "background:var(--series-2)" }), "We bet it")) : null),
      card("How wrong was the model?", `Actual margin minus model margin, ${margins.length} final games. Centered on 0 and narrow is good.`, margins.length ? residEl : empty("No final scores in range yet."))));
    if (totals.length) plots.append(h("div", { class: "grid plots" },
      card("Scoring forecast", `${totals.length} finals · Above the diagonal means the teams scored more than projected. Select a game for detail.`, totalEl),
      card("Total points off target", "Final minus projected total in five-point bands. Negative values mean a lower-scoring game than expected.", errorEl)));
    const order = h("select", { class: "input" }, ["Home spread", "Total"].map((text,i) =>
      h("option", { text, value: i, selected: i === state.measure })));
    order.addEventListener("change", () => { state.measure = Number(order.value); draw(); });
    root.append(card(`${rows.length} games`, "Our number, the closing line, and what happened. Select a game for the full story.",
      h("label", { class: "desk-only" }, "Sort comparison columns by ", order), sortableTable([
      { key: "date", label: "Date", render: (g) => shortDate(g.date) },
      { key: "game", label: "Game", wide: true, sort: (g) => g.away, render: (g) => h("span", { class: "with-crests" }, crest(D, g.away, 24), crest(D, g.home, 24), ` ${g.away} at ${g.home}${g.neutral ? " (N)" : ""}`) },
      ...["Measure", "Model", "Market", "Actual", "Model error", "Market error"].map((label, i) => ({
        key: "accuracy" + i, label, right: i !== 0, only: "desk",
        sort: g => i ? Number(gameRows(g)[state.measure][i].replace("−", "-")) || 0 : g.home,
        render: g => h("div", { class: "paired" }, gameRows(g).map(row => h("span", { text: row[i] }))),
      })),
      { key: "pocket", label: "Model, market, actual", only: "phone", wide: true, render: (g) => pocket(g) },
      { key: "gap", only: "desk", label: "Spread gap", right: true, sort: g => gap(g) ?? -1, render: g => fmt.num(gap(g)) },
      { key: "score", label: "Final or tip", right: true, sort: (g) => (g.result ? 1 : 0), render: (g) => h("span", { "data-live": g.id }, standingText(g)) },
      { key: "pick", label: "Pick", sort: (g) => (picksByGame.has(g.date + ":" + g.id) ? 1 : 0), render: (g) => picksByGame.get(g.date + ":" + g.id)?.selection || "" },
    ], rows, { sortKey: "date", stack: true, rowKey: (g) => g.date + g.id, detail: (g) => gameDrill(g, picksByGame.get(g.date + ":" + g.id), D) })), h("div", { style: "height:16px" }), plots);
    plots.addEventListener("toggle", () => { state.charts = plots.open; if (plots.open) drawPlots(); });

    const drawPlots = () => {
      const actual = g => g.result.home_score + g.result.away_score;
      if (totals.length) {
        scatter(totalEl, {
          diagonal: true, xLabel: "Projected total", yLabel: "Final total",
          points: totals.map(g => ({
            x: g.model.total, y: actual(g),
            tipRows: gameTip(g, true),
            onClick: () => D.go("games", { id: g.id }),
          })),
        });
        histogram(errorEl, { values: totals.map(g => actual(g) - g.model.total), binWidth: 5, xFormat: v => fmt.signed(v, 0) });
      }
      if (lined.length) scatter(scatterEl, {
        diagonal: true, xLabel: "Market home spread", yLabel: "Model home line", format: (v) => fmt.line(v),
        points: lined.map((g) => ({
          x: g.close.home_spread, y: g.model.home_line, highlight: picksByGame.has(g.date + ":" + g.id),
          tipRows: gameTip(g, false),
          onClick: () => D.go("games", { id: g.id }),
        })),
      });
      if (margins.length) histogram(residEl, {
        values: margins.map((g) => g.result.home_score - g.result.away_score + g.model.home_line),
        binWidth: 4, xFormat: (v) => fmt.signed(v, 0), label: "games",
      });
    };
  };
  draw();
  const onScores = () => {
    if (!root.contains(rest)) return document.removeEventListener("scores", onScores);
    for (const el of rest.querySelectorAll("[data-live]")) { const g = D.games.findLast((x) => String(x.id) === el.dataset.live); if (g) el.textContent = standingText(g); }
  };
  document.addEventListener("scores", onScores);
}

// "61-72", "61-58, 4:10 - 2nd", or the tip time.
function standingText(g) {
  const sc = scoreOf(g), ph = phase(g);
  return sc ? `${sc.away}-${sc.home}${sc.final ? "" : ", " + sc.text}` : ph === "next" ? tipTime(g.tipoff) : ph === "off" ? "Called off" : "Awaiting score";
}
// Both markets as a small grid, for a phone: a row each, so a number always sits by its name.
function pocket(g) {
  const rows = gameRows(g), cols = ["Model", "Market", ...(finalScore(g.result) ? ["Actual"] : [])];
  return h("div", { class: "pocket", style: `--n:${cols.length}` }, h("span"), cols.map((c) => h("small", { text: c })), rows.map(([name, ...v]) => [h("small", { text: name }), cols.map((_, i) => h("b", { text: v[i] }))]));
}

function gap(g) {
  const c = g.close || {};
  return !Number.isFinite(c.home_spread) || !Number.isFinite(g.model?.home_line) ? null : Math.abs(g.model.home_line - c.home_spread);
}
