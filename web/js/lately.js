// What a team has done lately and who it plays next, from the games saved on the site: a line each, with how it
// did against DraftKings' closing spread. Shared by Teams (one team) and Matchup (both, side by side).
import { h, card, fmt, shortDate, tipTime } from "./util.js";
import { crest } from "./crest.js";
import { margin, outcome, phase, played, scoreOf } from "./score.js";
import { lineOf } from "./viz/gapboard.js";

// Newest first, each game once.
function gamesOf(D, team) {
  const seen = new Set();
  return [...D.games.map(played), ...(D.meta.preview || [])].filter((g) => (g.home === team || g.away === team) && !seen.has(String(g.id)) && seen.add(String(g.id)))
    .sort((a, b) => b.tipoff.localeCompare(a.tipoff));
}
const over = (g) => phase(g) === "final" && scoreOf(g);

// One game as this team saw it. {m: points it beat the line by, or null; el}
function line(D, team, g) {
  const side = g.home === team ? "home" : "away", them = side === "home" ? "away" : "home", hs = lineOf(g).home_spread, sc = scoreOf(g), ph = phase(g);
  const bet = Number.isFinite(hs) ? { market: "spread", side, line: side === "home" ? hs : -hs } : null, m = sc?.final && bet ? margin(bet, sc) : null;
  const score = sc ? `${sc[side]}-${sc[them]}` : "", road = side === "away" && !g.neutral, said = shortDate(g.date) + (g.neutral ? ", neutral site" : "");
  return { m, el: h("a", { class: `gl ${ph}`, "data-tone": m == null ? "ahead" : m > 0 ? "good" : m < 0 ? "bad" : "even", href: "#matchup?" + new URLSearchParams({ ...(D.home ? {} : { sport: D.sport.id }), game: g.id, away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 }) },
    crest(D, g[them], 36),
    h("div", { class: "gl-main" }, h("b", { text: sc?.final ? `${sc[side] > sc[them] ? "Won" : "Lost"} ${score} ${road ? "at" : "vs"} ${g[them]}` : `${road ? "At" : "Against"} ${g[them]}` }),
      h("small", { text: sc?.final ? said : ph === "live" ? (sc ? `${score}, ${sc.text}` : "Under way") : `${g.date === D.meta.today ? "Today" : said}, ${tipTime(g.tipoff)}` })),
    h("div", { class: "sq-bet" }, h("b", {}, h("i", { class: "mark", "aria-hidden": "true", text: m == null ? "" : m > 0 ? "✓" : m < 0 ? "✕" : "" }), !bet ? "No line" : bet.line === 0 ? "Even" : fmt.line(bet.line)),
      m == null ? null : h("small", { class: "sq-note", text: outcome(bet, sc).text }))) };
}
// "3-1" against the line, or "" when none of them had one.
function against(rows) {
  const n = (f) => rows.filter((r) => r.m != null && f(r.m)).length, w = n((m) => m > 0), l = n((m) => m < 0), p = n((m) => m === 0);
  return w + l + p ? `${w}-${l}${p ? `-${p}` : ""}` : "";
}
const list = (rows) => h("div", { class: "game-list" }, rows.map((r) => r.el));

export function lately(D, team) {
  const games = gamesOf(D, team), next = games.filter((g) => ["live", "next"].includes(phase(g)) && g.date >= D.meta.today).at(-1);
  const rows = games.filter(over).slice(0, 5).map((g) => line(D, team, g)), ats = against(rows);
  if (!rows.length && !next) return null;
  return h("div", { class: "lately" }, next ? [h("h4", { text: phase(next) === "live" ? "Playing now" : "Next" }), list([line(D, team, next)])] : null,
    rows.length ? [h("h4", { style: next ? "margin-top:20px" : "" }, "Lately", ats ? h("span", { text: `${ats} against DraftKings' closing line` }) : null), list(rows)] : null);
}

// Both teams' games before this one, next to each other. Null when neither has any saved.
export function bothLately(D, teams, g) {
  const sides = teams.map((team) => ({ team, rows: gamesOf(D, team).filter((x) => over(x) && (!g || (String(x.id) !== String(g.id) && x.tipoff < g.tipoff))).slice(0, innerWidth < 700 ? 3 : 5).map((x) => line(D, team, x)) }));
  if (!sides.some((x) => x.rows.length)) return null;
  return card(g && over(g) ? "Coming in" : "Lately", "Each team's last games, against DraftKings' closing line.", h("div", { class: "lately two" }, sides.map(({ team, rows }) =>
    h("div", {}, h("h4", {}, team, against(rows) ? h("span", { text: against(rows) }) : null), rows.length ? list(rows) : h("p", { class: "sub", text: "No games saved yet." })))));
}
