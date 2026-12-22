import { comparison, pickRows } from "../comparison.js";
import { h, fmt, card, empty, shortDate, resultBadge, downloadCsv } from "../util.js";
import { viewHead } from "../app.js";
import { filterRow, inRange } from "../filters.js";
import { gameDrill, sortableTable } from "./drill.js";
import { pausedPanel, ruleTag, ruleName } from "../rules.js";

// On a rule pick, EV and edge are the model's opinion of a bet the rule chose.
const modelView = (p, text) => (p.rule
  ? h("span", { title: "The model's view of this bet; the rule selected it" }, text, h("small", { class: "model-view", text: "model view" }))
  : text);

const state = { range: "season", market: "all", result: "all", q: "" };

export default function render(root, D) {
  if (D.meta.picks_paused && !D.picks.length) {
    viewHead(root, "Pick history", "Every real-money pick, once there are some.");
    return root.append(pausedPanel(D, "No real picks yet, on purpose"));
  }
  const gameKey = (g) => g.date + ":" + g.id;
  const games = new Map(D.games.map((g) => [gameKey(g), g]));
  const draw = () => {
    root.replaceChildren();
    const q = state.q.toLowerCase();
    const rows = D.picks.filter((p) => inRange(p.date, state.range, D.meta.today)
      && (state.market === "all" || p.market === state.market)
      && (state.result === "all" || p.result === state.result)
      && (!q || p.home.toLowerCase().includes(q) || p.away.toLowerCase().includes(q)));
    viewHead(root, "Pick history", `${rows.length} picks. Click any row to dig in.`,
      h("button", { class: "btn", onclick: () => downloadCsv("picks.csv", rows), text: "Export CSV" }));
    root.append(filterRow(state, draw, { results: true, search: true }));
    if (!rows.length) return root.append(empty(D.picks.length ? "No picks match these filters." : "No picks yet."));
    root.append(card(null, null, sortableTable([
      { key: "date", label: "Date", render: (p) => shortDate(p.date) },
      { key: "selection", label: "Pick" },
      { key: "rule", label: "Rule", sort: (p) => (p.rule ? ruleName(D, p.rule) : ""), render: (p) => p.rule
        ? ruleTag(D, p.rule) : h("span", { class: "muted", title: "Chosen by the model's EV picker", text: "EV picker" }) },
      { key: "game", label: "Game", sort: (p) => p.away, render: (p) => h("span", { class: "muted", text: `${p.away} at ${p.home}` }) },
      { key: "accuracy", label: "At selection", sort: p => p.line, render: p =>
        comparison(pickRows(p, games.get(p.date + ":" + p.game_id)), "Absolute errors · points") },
      { key: "price", label: "Price", right: true, render: (p) => fmt.price(p.price) },
      { key: "units", label: "Stake", right: true, render: (p) => p.units + "u" },
      { key: "raw_edge", label: "Edge", right: true, render: (p) => modelView(p, fmt.num(p.raw_edge)) },
      { key: "ev", label: "EV", right: true, render: (p) => modelView(p, fmt.pct(p.ev)) },
      { key: "clv", label: "CLV", right: true, sort: (p) => p.clv ?? -99, render: (p) => fmt.signed(p.clv) },
      { key: "result", label: "Result", render: (p) => resultBadge(p.result) },
      { key: "profit", label: "Units", right: true, sort: (p) => p.profit ?? 0, render: (p) => fmt.units(p.profit) },
    ], rows, {
      sortKey: "date", rowKey: (p) => p.pick_id,
      detail: (p) => gameDrill(games.get(p.date + ":" + p.game_id), p, D),
    })));
  };
  draw();
}
