import { h, fmt, card, empty, shortDate, tipTime } from "../util.js";
import { scatter, histogram } from "../charts.js";
import { viewHead } from "../app.js";
import { filterRow, inRange } from "../filters.js";
import { gameDrill, sortableTable } from "./drill.js";

const state = { range: "30", status: "all", q: "" };

export default function render(root, D, params) {
  const picksByGame = new Map(D.picks.map((p) => [p.date + ":" + p.game_id, p]));
  const draw = () => {
    root.replaceChildren();
    viewHead(root, "Games", "Every D1 game the model has projected — the research dataset. Click a dot or row for detail.");
    if (params.id) {
      const g = [...D.games].reverse().find((x) => x.id === params.id);
      if (g) root.append(card(`${g.away} at ${g.home}`, `${shortDate(g.date)} · ${tipTime(g.tipoff)}`, gameDrill(g, picksByGame.get(g.date + ":" + g.id), D)),
        h("div", { style: "height:16px" }));
    }
    root.append(filterRow(state, draw, { markets: false, statuses: true, search: true }));
    const q = state.q.toLowerCase();
    const rows = D.games.filter((g) => inRange(g.date, state.range, D.meta.today)
      && (!q || g.home.toLowerCase().includes(q) || g.away.toLowerCase().includes(q))
      && (state.status === "all" || (state.status === "final" ? g.result : state.status === "upcoming" ? !g.result : (g.close || {}).home_spread != null)));
    if (!rows.length) return root.append(empty("No games match these filters."));

    const lined = rows.filter((g) => (g.close || {}).home_spread != null);
    const finals = rows.filter((g) => g.result);
    const scatterEl = h("div"), residEl = h("div");
    root.append(h("div", { class: "grid g2" },
      card("Model vs market spread", `${lined.length} games with a line. On the diagonal = agreement; far off it = a big disagreement.`, lined.length ? scatterEl : empty("No lines in range."),
        lined.length ? h("div", { class: "legend" },
          h("span", {}, h("i", { class: "box", style: "background:var(--series-1);opacity:.6" }), "Game"),
          h("span", {}, h("i", { class: "box", style: "background:var(--series-2)" }), "We bet it")) : null),
      card("How wrong was the model?", `Actual margin minus model margin, ${finals.length} final games. Centered on 0 and narrow is good.`, finals.length ? residEl : empty("No final scores in range yet."))));
    root.append(h("div", { style: "height:16px" }), card(`${rows.length} games`, null, sortableTable([
      { key: "date", label: "Date", render: (g) => shortDate(g.date) },
      { key: "game", label: "Game", sort: (g) => g.away, render: (g) => `${g.away} at ${g.home}${g.neutral ? " (N)" : ""}` },
      { key: "model", label: "Model", right: true, sort: (g) => g.model.home_line, render: (g) => fmt.line(g.model.home_line) },
      { key: "market", label: "Market", right: true, sort: (g) => (g.close || {}).home_spread ?? 99, render: (g) => fmt.line((g.close || {}).home_spread) },
      { key: "gap", label: "Gap", right: true, sort: (g) => gap(g) ?? -1, render: (g) => fmt.num(gap(g)) },
      { key: "mtotal", label: "Model tot", right: true, sort: (g) => g.model.total, render: (g) => fmt.num(g.model.total, 0) },
      { key: "total", label: "Mkt tot", right: true, sort: (g) => (g.close || {}).total ?? 0, render: (g) => (g.close || {}).total ?? "—" },
      { key: "score", label: "Final", right: true, sort: (g) => (g.result ? 1 : 0), render: (g) => (g.result ? `${g.result.away_score}-${g.result.home_score}` : tipTime(g.tipoff)) },
      { key: "pick", label: "Pick", sort: (g) => (picksByGame.has(g.date + ":" + g.id) ? 1 : 0), render: (g) => picksByGame.get(g.date + ":" + g.id)?.selection || "" },
    ], rows, { sortKey: "date", rowKey: (g) => g.date + g.id, detail: (g) => gameDrill(g, picksByGame.get(g.date + ":" + g.id), D) })));

    requestAnimationFrame(() => {
      if (lined.length) scatter(scatterEl, {
        diagonal: true, xLabel: "Market home spread", yLabel: "Model home line", format: (v) => fmt.line(v),
        points: lined.map((g) => ({
          x: g.close.home_spread, y: g.model.home_line, highlight: picksByGame.has(g.date + ":" + g.id),
          tipRows: [{ value: `${g.away} at ${g.home}` }, { value: `Model ${fmt.line(g.model.home_line)}`, label: `Market ${fmt.line(g.close.home_spread)}` }],
          onClick: () => D.go("games", { id: g.id }),
        })),
      });
      if (finals.length) histogram(residEl, {
        values: finals.map((g) => g.result.home_score - g.result.away_score + g.model.home_line),
        binWidth: 4, xFormat: (v) => fmt.signed(v, 0), label: "games",
      });
    });
  };
  draw();
}

function gap(g) {
  const c = g.close || {};
  return c.home_spread == null ? null : Math.abs(g.model.home_line - c.home_spread);
}
