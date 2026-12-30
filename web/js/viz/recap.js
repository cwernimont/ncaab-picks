// Last night in ten seconds: the paper record as tiles turning over, then three small stories.
// Losses get the same space as wins, and the model's worst miss sits beside its best shot.
import { h, fmt, shortDate } from "../util.js";
import { crest } from "../crest.js";
import { hideTip, showTip } from "../charts.js";
import { lastNight } from "../rules.js";
import { finalScore } from "../comparison.js";
import { margin, outcome } from "../score.js";
import { reveal } from "../motion.js";
import { selection } from "../views/paper.js";

const num = Number.isFinite;
const dayBefore = (iso) => new Date(Date.parse(iso + "T12:00:00Z") - 86400000).toISOString().slice(0, 10);
// No date, no name: a season's first day has no night before it, nor has a page whose games didn't load.
export const nightName = (D, date) => (!date ? "" : date === dayBefore(D.meta.today) ? "Last night" : shortDate(date));

// The latest earlier day with finals the model had projected.
export function lastFinals(D) {
  const done = D.games.filter((g) => g.date < D.meta.today && finalScore(g.result) && num(g.proj?.home_pts) && num(g.proj?.away_pts));
  const date = done.map((g) => g.date).sort().at(-1);
  return { date, games: done.filter((g) => g.date === date) };
}

// How far off our score was, both teams together, from the rounded score we show.
export const miss = (g) => Math.abs(Math.round(g.proj.home_pts) - g.result.home_score) + Math.abs(Math.round(g.proj.away_pts) - g.result.away_score);
export const off = (g) => { const m = miss(g); return m ? `${m} point${m === 1 ? "" : "s"} off` : "On the nose"; };
export const both = (g) => `We said ${Math.round(g.proj.away_pts)}-${Math.round(g.proj.home_pts)}. It finished ${g.result.away_score}-${g.result.home_score}.`;

export function story(D, label, g, big, small) {
  return h("a", { class: "story", href: "#matchup?" + new URLSearchParams({ game: g.id, away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 }) },
    h("small", { text: label }),
    h("div", { class: "story-teams" }, crest(D, g.away, 34), crest(D, g.home, 34), h("b", { text: big })),
    h("p", { text: small }));
}

export function recap(D) {
  const L = lastFinals(D), P = lastNight(D);
  const date = [L.date, P?.date].filter(Boolean).sort().at(-1);
  if (!date) return null;
  const items = [];
  if (P?.date === date && P.graded.length) {
    const rows = [...P.graded].sort((a, b) => "WPL".indexOf(a.result) - "WPL".indexOf(b.result));
    const said = { W: "Won", L: "Lost", P: "Pushed" };
    items.push(h("div", { class: "story record" }, h("small", { text: "Test bets" }),
      h("div", { class: "story-score" }, h("b", { text: P.record }), h("span", { text: fmt.units(P.units) })),
      reveal(h("div", { class: "waffle mini", role: "img", "aria-label": `${P.w} won, ${P.l} lost${P.p ? `, ${P.p} pushed` : ""}` }, rows.map((p, i) => h("i", { class: p.result, style: `--i:${i * 3}`,
        onpointerenter: (e) => showTip(e, [{ value: `${selection(p)} ${fmt.price(p.price)}` }, { value: p.matchup || "" }, { value: said[p.result], label: fmt.units(p.profit) }]), onpointerleave: hideTip })))),
      h("p", {}, h("a", { href: "#paper?see=results", text: "Bet by bet" }))));
    const byId = new Map(D.games.map((g) => [g.date + ":" + g.id, g]));
    const close = P.graded.map((p) => { const g = byId.get(p.date + ":" + p.game_id), sc = g && finalScore(g.result) ? { away: g.result.away_score, home: g.result.home_score } : null; return { p, g, sc, m: margin(p, sc) }; })
      .filter((q) => q.m).sort((a, b) => Math.abs(a.m) - Math.abs(b.m))[0];
    if (close && D.teams) items.push(story(D, "Closest call", close.g, outcome(close.p, close.sc).text, `${selection(close.p)}, and it finished ${close.sc.away}-${close.sc.home}.`));
  }
  if (L.date === date && L.games.length > 1) {
    const by = [...L.games].sort((a, b) => miss(a) - miss(b)), best = by[0], worst = by.at(-1);
    items.push(story(D, "Closest to the pin", best, off(best), both(best)),
      story(D, "Our worst miss", worst, off(worst), both(worst)));
  }
  if (!items.length) return null;
  return h("section", { class: "recap", "aria-label": nightName(D, date) },
    h("header", {}, h("h3", { text: nightName(D, date) + ", in ten seconds" }), h("small", { class: "muted", text: "\"Points off\" adds both teams' misses together." })),
    h("div", { class: "stories" }, items));
}
