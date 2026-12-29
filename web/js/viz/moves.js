// How DraftKings' line moved on one game, opener to tip-off, with a ring where our paper bets got in.
// The numbers are the desk's own saved quotes (site/data/moves.json, quant/site/export.py `moves_doc`).
import { h, card, fmt, tipTime } from "../util.js";
import { lineChart } from "../charts.js";
import { abbr } from "../crest.js";
import { distinct, ruleHref, ruleName } from "../rules.js";

const MIN = 60000;
const when = (t) => new Date(+t).toLocaleDateString("en-US", { timeZone: "America/New_York", weekday: "short" }) + " " + tipTime(new Date(+t).toISOString()).replace(" ET", "");
const half = (v) => String(Math.round(v * 2) / 2);

export async function lineMoves(D, g) {
  const path = (await D.moves())[g.id] || [];
  if (!path.length) return null;
  // The last number stood until tip-off, or stands as of our last look.
  const tip = Date.parse(g.tipoff), end = Math.min(Date.parse(D.meta.generated) || Date.now(), tip), waiting = Date.now() < tip;
  const bets = distinct((D.shadow.picks || []).filter((p) => String(p.game_id) === String(g.id) && !p.late && p.result !== "void" && p.line != null));
  const one = (market, k, name, say, tick) => {
    const pts = path.filter((q) => q[k] != null).map((q) => ({ x: q[0] * MIN, y: q[k] }));
    if (!pts.length) return null;
    const first = pts[0].y, last = pts.at(-1).y, moved = Math.abs(last - first);
    if (end > pts.at(-1).x) pts.push({ x: end, y: last });
    const mine = bets.filter((p) => p.market === market).map((p) => {
      const away = p.side === "away", y = away ? -p.line : p.line;
      // Better for us when the number we hold beats the one on the board.
      const got = market === "total" ? (p.side === "over" ? last - y : y - last) : away ? last - y : y - last;
      const bet = market === "total" ? `${p.side === "over" ? "Over" : "Under"} ${half(y)}` : `${abbr(D, p[p.side])} ${fmt.line(p.line)}`;
      return { rule: p.rule, x: Math.max(pts[0].x, Math.min(end, Date.parse(p.entry_at || p.posted_at))), y, bet, got, close: p.entry === "close" };
    });
    const plot = h("div", { class: "plot" });
    requestAnimationFrame(() => { if (plot.isConnected) lineChart(plot, { series: [{ name, color: "var(--series-1)", points: pts }], fit: true, height: 190, marks: mine.map((m) => ({ ...m, label: `Our paper bet: ${m.bet}` })), yFormat: say, tickFormat: tick, xFormat: when }); });
    return h("div", {}, h("h4", {}, name + " ", h("span", { text: `${say(first)}${moved ? ` → ${say(last)}` : path.some((q) => q[k] != null && q[k] !== first) ? ", moved and came back" : waiting ? ", hasn't moved" : ", never moved"}` })), plot,
      mine.map((m) => h("p", { class: "small" }, h("i", { class: "bet-ring", "aria-hidden": "true" }), h("b", { text: m.bet }), ` ${m.close ? "bet the last number." : m.got ? `${m.got > 0 ? (waiting ? "beats" : "beat") : waiting ? "is behind" : "lost to"} the ${waiting ? "current" : "closing"} number by ${half(Math.abs(m.got))} point${Math.abs(m.got) === 1 ? "" : "s"}.` : `${waiting ? "is still" : "was also"} the ${waiting ? "current" : "closing"} number.`} `, h("a", { href: ruleHref(m.rule) + (D.home ? "" : "&sport=" + D.sport.id), text: ruleName(D, m.rule) }))));
  };
  const parts = [one("spread", 1, "Spread", (v) => `${abbr(D, g.home)} ${fmt.line(+v.toFixed(1))}`, (v) => fmt.line(+v.toFixed(1))), one("total", 2, "Total", (v) => String(+v.toFixed(1)), (v) => String(+v.toFixed(1)))].filter(Boolean);
  return card("How the line moved", [bets.length ? "A ring marks where our paper bet got in." : "We have no paper bet on this game.", `DraftKings' number from when we first saw it${waiting ? "" : " to tip-off"}. Under each chart: the bet, how it did against the ${waiting ? "current" : "closing"} number, and the rule that made it.`], h("div", { class: "grid g2 moves" }, parts));
}
