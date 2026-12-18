import { h, fmt } from "./util.js";

const labels = ["Model", "Market", "Actual", "Model error", "Market error"];
const valid = Number.isFinite;
export function finalScore(result) {
  return [result?.away_score, result?.home_score].every(n => Number.isInteger(n) && n >= 0);
}

// The home spread is the negative of the home team's winning margin.
export function compare(model, market, result, side) {
  const total = side === "total";
  let actual = null;
  if (finalScore(result)) {
    const { home_score: home, away_score: away } = result;
    if (total) actual = home + away;
    if (side === "home") actual = away - home;
    if (side === "away") actual = home - away;
  }
  const error = n => valid(n) && valid(actual) ? Math.abs(n - actual) : null;
  return [model, market, actual, error(model), error(market)].map((n,i) =>
    !valid(n) ? "—" : i < 3 && !total ? fmt.signed(n,1) : fmt.num(n,1));
}

export function gameRows(g, line = g.close) {
  return [
    ["Home spread", ...compare(g.model?.home_line, line?.home_spread, g.result, "home")],
    ["Total", ...compare(g.model?.total, line?.total, g.result, "total")],
  ];
}

export function pickRows(p, g, closing = false) {
  const result = finalScore(g?.result) ? g.result : ["W","L","P"].includes(p.result) ? p : null;
  const side = p.market === "total" ? "total" : p.side;
  const label = side === "total" ? "Total" : side === "home" ? "Home spread" : "Away spread";
  return [[label, ...compare(p.model_line, closing ? p.close_line : p.line, result, side)]];
}

export function comparison(rows, caption) {
  return h("div", { class: "accuracy", role: "group", "aria-label": caption },
    h("strong", { text: caption }),
    rows.map(([name, ...values]) => h("div", { class: "accuracy-row" },
      h("b", { text: name }),
      values.map((text,i) => h("span", {}, h("small", { text: labels[i] }), text)))));
}

export function gameTip(g, total) {
  const [name, ...values] = gameRows(g)[total ? 1 : 0];
  return [{ value: g.away + " at " + g.home }, { value: g.date, label: name + " · close" },
    ...values.map((value,i) => ({ value, label: labels[i] }))];
}
