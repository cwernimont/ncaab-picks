import { comparison, pickRows } from "../comparison.js";
import { h, fmt, card, empty, shortDate, resultBadge, downloadCsv } from "../util.js";
import { viewHead } from "../app.js";
import { filterRow, inRange } from "../filters.js";
import { gameDrill, sortableTable } from "./drill.js";
import { book, ruleHref, ruleTag, ruleName } from "../rules.js";
import { segmented } from "../util.js";
import { reveal } from "../motion.js";
import { waffle } from "./paper.js";

// On a rule pick, EV and edge are the model's opinion of a bet the rule chose.
const modelView = (p, text) => (p.rule
  ? h("span", { title: "The model's view of this bet; the rule selected it" }, text, h("small", { class: "model-view", text: "model view" }))
  : text);

const state = { range: "season", market: "all", result: "all", q: "" };

// Every graded paper bet, night by night, newest first.
function paperHistory(root, D) {
  const rulesById = Object.fromEntries((D.shadow?.rules || []).map((r) => [r.id, r])), graded = book(D.shadow?.picks || [], D.meta.today).graded;
  if (!graded.length) return root.append(empty("No graded paper bets yet. Each one becomes a square here."));
  const box = h("div");
  root.append(box);
  let nights = 14;
  const draw = () => {
    const rows = graded.filter((p) => state.market === "all" || p.market === state.market), days = [...new Set(rows.map((p) => p.date))].sort().reverse();
    box.replaceChildren(h("div", { class: "filters" }, segmented([["all", "All markets"], ["spread", "Spread"], ["total", "Total"]], state.market, (v) => { state.market = v; draw(); })),
      card(null, null, h("div", { class: "legend" }, h("span", {}, h("i", { class: "sq W" }), "Won"), h("span", {}, h("i", { class: "sq L" }), "Lost"), h("span", { text: "Select a square for the rule behind it." })),
        days.slice(0, nights).map((d) => {
          const ps = rows.filter((p) => p.date === d).sort((a, b) => "WPL".indexOf(a.result) - "WPL".indexOf(b.result)), n = (r) => ps.filter((p) => p.result === r).length;
          return h("section", { class: "night" }, h("header", {}, h("b", { text: shortDate(d) }), h("span", { text: `${n("W")}-${n("L")}${n("P") ? "-" + n("P") : ""}, ${fmt.units(ps.reduce((a, p) => a + (p.profit || 0), 0))}` })),
            reveal(waffle(ps, rulesById, (p) => { location.hash = ruleHref(p.rule); })));
        }),
        days.length > nights ? h("button", { type: "button", class: "btn more", text: `Show all ${days.length} nights`, onclick: () => { nights = Infinity; draw(); } }) : null));
  };
  draw();
}

export default function render(root, D) {
  if (D.meta.picks_paused && !D.picks.length) {
    viewHead(root, "Pick history", "No real-money picks yet. Until a rule earns them, here is every paper bet, one square each.");
    return paperHistory(root, D);
  }
  const gameKey = (g) => g.date + ":" + g.id;
  const games = new Map(D.games.map((g) => [gameKey(g), g]));
  const draw = () => {
    root.replaceChildren();
    const q = state.q.toLowerCase();
    const rows = D.picks.filter((p) => inRange(p.date, state.range, D.meta.today)
      && (state.market === "all" || p.market === state.market)
      && (state.result === "all" || p.result === state.result)
      && (!q || [p.home, p.away].some((t) => `${t} ${D.fullName(t)}`.toLowerCase().includes(q))));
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
