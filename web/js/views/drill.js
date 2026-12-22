import { comparison, pickRows, gameRows, finalScore } from "../comparison.js";
// Drill-down panel shared by Pick history and Games: ratings, projection, line timeline, result.
import { h, fmt, tipTime, shortDate } from "../util.js";
import { ruleName } from "../rules.js";

const kv = (pairs) => h("div", { class: "kv" }, pairs.flatMap(([k, v]) => [h("span", { text: k }), h("span", { text: v })]));

export function gameDrill(g, pick, D) {
  const box = h("div", { class: "drill" });
  if (g) {
    box.append(h("div", {}, h("h4", { text: "Ratings (morning of)" }), kv([
      [`${g.away} Power rank`, "#" + g.ar.rank], [`${g.home} Power rank`, "#" + g.hr.rank],
      [`${g.away} AdjO / AdjD`, `${fmt.num(g.ar.adjoe)} / ${fmt.num(g.ar.adjde)}`],
      [`${g.home} AdjO / AdjD`, `${fmt.num(g.hr.adjoe)} / ${fmt.num(g.hr.adjde)}`],
      ["Tempo", `${fmt.num(g.ar.adjt)} / ${fmt.num(g.hr.adjt)}`],
    ])));
    box.append(h("div", {}, h("h4", { text: "Projection" }), kv([
      ["Score", `${g.away} ${fmt.num(g.proj.away_pts)} · ${g.home} ${fmt.num(g.proj.home_pts)}`],
      ["Model line (home)", fmt.line(g.model.home_line)],
      ["Model total", fmt.num(g.model.total)],
      ["Raw (before slate calibration)", `${fmt.line(+(-g.proj.margin).toFixed(1))} · ${fmt.num(g.proj.total)}`],
      ["Possessions", fmt.num(g.proj.poss)],
      ["Venue", g.neutral ? "Neutral" : `${g.home} home`],
    ])));
    const o = g.open || {}, f = g.first || {}, c = g.close || {};
    box.append(h("div", {}, h("h4", { text: "Line history (home spread · total)" }),
      h("div", { class: "timeline" },
        step("Open", o.home_spread, o.total), "→", step("First seen", f.home_spread, f.total, f.at), "→", step("Close", c.home_spread, c.total, c.at))));
    for (const [name, line] of [["Closing", c], ["First seen", g.first], ["Opening", g.open]]) {
      if (line) box.append(comparison(gameRows(g, line), name + " line · absolute errors in points"));
    }
    if (finalScore(g.result)) {
      const m = g.result.home_score - g.result.away_score, t = g.result.home_score + g.result.away_score;
      box.append(h("div", {}, h("h4", { text: "Result" }), kv([
        ["Final", `${g.away} ${g.result.away_score} · ${g.home} ${g.result.home_score}`],
        ...(Number.isFinite(g.model.home_line) ? [["Margin vs model", fmt.signed(m + g.model.home_line)]] : []),
        ...(Number.isFinite(g.model.total) ? [["Total vs model", fmt.signed(t - g.model.total)]] : []),
        ...(c.home_spread != null ? [["Home vs spread", fmt.signed(m + c.home_spread)]] : []),
        ...(c.total != null ? [["Total vs line", fmt.signed(t - c.total)]] : []),
      ])));
    }
  }
  if (pick) {
    box.append(comparison(pickRows(pick, g), "At selection · absolute errors in points"));
    if (pick.close_line != null) box.append(comparison(pickRows(pick, g, true), "Pick at close · absolute errors in points"));
    box.append(h("div", {}, h("h4", { text: "Our pick" }), kv([
      ["Pick", `${pick.selection} ${fmt.price(pick.price)}`],
      ["Locked", pick.made_at.replace("T", " ").replace("Z", " UTC")],
      ["Model fair line", pick.market === "total" ? fmt.num(pick.model_line) : fmt.signed(pick.model_line)],
      ...(pick.rule ? [["Rule", ruleName(D, pick.rule)]] : []),
      [pick.rule ? "Win prob · EV (model view)" : "Win prob · EV", `${fmt.pct(pick.prob)} · ${fmt.pct(pick.ev)}`],
      ["Closing line · CLV", `${pick.close_line ?? "—"} · ${fmt.signed(pick.clv)}`],
      ["Result", `${pick.result}${pick.profit != null ? " " + fmt.units(pick.profit) : ""}`],
    ])));
  }
  if (g) {
    box.append(h("div", { style: "display:flex;gap:8px;align-items:flex-end" },
      h("a", { class: "btn", href: "#matchup?" + new URLSearchParams({ away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 }), text: "Compare teams →" })));
  }
  return box;
}

function step(label, spread, total, at) {
  return h("div", { class: "step" }, h("small", { text: label + (at ? " · " + shortDate(at.slice(0, 10)) : "") }),
    `${fmt.line(spread)} · ${total ?? "—"}`);
}

const PAGE = 50, POCKET = 12; // rows at first, and on a phone; "Show more" adds four times as many
// `stack`: on a phone each row becomes a small labeled card, and the headings a strip to sort by.
export function sortableTable(cols, rows, { sortKey, sortDir = -1, detail, rowKey, stack = false }) {
  let key = sortKey, dir = sortDir, open = new Set(), step = stack && innerWidth < 700 ? POCKET : PAGE, shown = step;
  const table = h("table", { class: "data" + (stack ? " stack" : "") }), more = h("div");
  const draw = () => {
    const col = cols.find((c) => c.key === key) || cols[0];
    const sorted = [...rows].sort((a, b) => {
      const va = col.sort ? col.sort(a) : a[col.key], vb = col.sort ? col.sort(b) : b[col.key];
      return (va > vb ? 1 : va < vb ? -1 : 0) * dir;
    });
    const head = h("tr", {}, cols.map((c) => h("th", {
      class: [c.only ? c.only + "-only" : "", c.right ? "r" : "", c.key === key ? "sorted" + (dir > 0 ? " asc" : "") : ""].join(" "),
      onclick: () => { if (key === c.key) dir = -dir; else { key = c.key; dir = -1; } draw(); },
      text: c.label,
    })));
    const body = h("tbody");
    for (const r of sorted.slice(0, shown)) {
      const id = rowKey(r);
      body.append(h("tr", { class: "row", onclick: () => { open.has(id) ? open.delete(id) : open.add(id); draw(); } },
        cols.map((c) => { const v = c.render ? c.render(r) : r[c.key]; return h("td", { class: [c.right ? "r" : "", v === "" || v == null || /^[—\s]*$/.test(v instanceof Node ? v.textContent : v) ? "none" : "", c.wide ? "wide-cell" : "", c.only ? c.only + "-only" : ""].filter(Boolean).join(" "), "data-label": c.label }, v instanceof Node ? v : String(v ?? "—")); })));
      if (open.has(id)) body.append(h("tr", { class: "detail" }, h("td", { colspan: cols.length }, detail(r))));
    }
    table.replaceChildren(h("thead", {}, head), body);
    more.replaceChildren(...(rows.length > shown ? [h("button", { type: "button", class: "btn more", onclick: () => { shown += 4 * step; draw(); }, text: `Show more (${shown} of ${rows.length})` })] : []));
  };
  draw();
  return h("div", {}, h("div", { class: "table-wrap" }, table), more);
}

export { tipTime };
