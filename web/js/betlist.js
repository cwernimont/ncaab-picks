// Every list of bets on the page is made of these rows: the team's badge (both teams for a total), the
// bet, its game, where it stands, and the small bar once there is a score. A row opens its game.
import { h, fmt, etDay, resultBadge, shortDate, tipTime } from "./util.js";
import { abbr, crest } from "./crest.js";
import { stillThere } from "./advice.js";
import { tookButton } from "./mine.js";
import { ruleHref, stand } from "./rules.js";
import { betBar } from "./viz/livebars.js";
import { selection } from "./views/paper.js";

const line = (p, v) => (p.market === "total" ? fmt.num(v, 1) : fmt.line(v));
const day = (d) => new Date(d + "T12:00:00Z").toLocaleDateString("en-US", { weekday: "short", timeZone: "UTC" });
// Opener bets are made the evening before, so a clock time alone can read as after tip.
const posted = (p) => { const d = etDay(p.posted_at); return (d === p.date ? "" : shortDate(d) + ", ") + tipTime(p.posted_at).replace(/ ET$/, ""); };
const games = (D) => new Map([...(D.meta.preview || []), ...D.games].map((g) => [g.date + ":" + g.id, g]));
export const badges = (D, p) => h("span", { class: "bet-who" }, (p.market === "total" ? [p.away, p.home] : [p[p.side]]).map((t) => crest(D, t || "", p.market === "total" ? 28 : 36)));
export const versus = (D, p) => [h("span", { class: "long", text: `${p.away} at ${p.home}` }), h("span", { class: "short", text: `${abbr(D, p.away)} at ${abbr(D, p.home)}` })];

export function gameHref(D, p, g) {
  const at = D.home ? {} : { sport: D.sport.id };
  return g?.result ? "#games?" + new URLSearchParams({ ...at, id: p.game_id }) : "#matchup?" + new URLSearchParams({ ...at, game: p.game_id, away: p.away, home: p.home, neutral: g?.neutral ? 1 : 0 });
}

// open(g, row): opens a game its own way (Today's sheet). took(p): offer "I took it" and say whether the
// number can still be had. dated: say the day of a finished bet. rules: id -> rule, to name the one behind each bet.
// brief: leave out when it was posted, and the close until the game is on.
export function betList(D, picks, { open = null, took = () => false, dated = true, brief = false, rules = null } = {}) {
  const G = games(D), there = stillThere(D);
  return h("div", { class: "bets" }, picks.map((p) => {
    const g = G.get(p.date + ":" + p.game_id), t = stand(p, g || { id: p.game_id, tipoff: p.tipoff }), r = rules?.[p.rule];
    const mine = took(p), can = mine && there(p), bar = g && betBar(D, g, p, t.o?.tone);
    const when = { live: "Under way", waiting: "Awaiting score", next: (p.date > D.meta.today ? day(p.date) + " " : "") + tipTime(p.tipoff || g?.tipoff).replace(/ ET$/, "") }[t.at];
    const facts = [p.close_line == null ? null : `Close ${line(p, p.close_line)}${p.close_price == null ? "" : " at " + fmt.price(p.close_price)}`, p.clv == null ? null : h("span", { class: p.clv > 0 ? "tone-up" : p.clv < 0 ? "tone-down" : "", text: `CLV ${fmt.signed(p.clv, 1)}` }), p.posted_at && !brief ? "posted " + posted(p) : null]
      .filter(Boolean).flatMap((x, i) => (i ? [" · ", x] : [x]));
    const notes = [rules ? h("small", { class: "bet-rule" }, h("a", { href: ruleHref(p.rule) + (D.home ? "" : "&sport=" + D.sport.id), title: r?.name || p.rule, text: r?.name || p.rule })) : null,
      p.vetoed ? h("small", { class: "veto-tag", title: "The #5 guard would skip this bet: the line already moved against it", text: `The veto would skip it${p.move == null ? "" : `, line moved ${fmt.num(p.move, 1)}`}` }) : null,
      p.late ? h("small", { class: "late-tag", title: "Written long after its quote, so it counts toward no record", text: "Late, not counted" }) : null,
      can ? h("small", { class: "bet-can" + (can.gone ? " tone-down" : ""), text: can.text }) : null, brief && !can && facts.length ? h("small", { class: "num" }, facts) : null].filter(Boolean);
    return h("div", { class: "bet" + (bar ? " scored" : "") },
      badges(D, p),
      h("div", { class: "bet-main" },
        h("a", { href: gameHref(D, p, g), onclick: (e) => { if (!open || !g || e.metaKey || e.ctrlKey || e.shiftKey || e.button) return; e.preventDefault(); open(g, e.currentTarget.closest(".bet")); } }, h("b", { text: selection(p) }), " ", h("span", { class: "num", text: fmt.price(p.price) })),
        h("small", {}, versus(D, p), dated && t.at === "done" ? ` · ${shortDate(p.date)}` : null)),
      h("div", { class: "bet-res" }, t.at === "done" ? resultBadge(p.result === "void" ? "void" : t.o.tone) : h("span", { class: "badge" }, h("span", { class: "dot" }), when),
        t.graded ? h("span", { class: "num" + (p.profit > 0 ? " tone-up" : p.profit < 0 ? " tone-down" : ""), text: fmt.units(p.profit) }) : t.o && p.result !== "void" ? h("small", { text: "not graded yet" }) : null),
      notes.length || mine ? h("div", { class: "bet-more" }, h("div", {}, notes), mine ? tookButton(D, p) : null) : null,
      facts.length && !brief ? h("small", { class: "bet-facts num" }, facts) : null, bar);
  }));
}
