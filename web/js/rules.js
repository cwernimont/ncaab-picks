// Shadow rules as they appear outside the Paper trades tab: a rule's display name, a link
// to its row there, and the paper book's one-line summary for Today.
import { h, fmt, shortDate } from "./util.js";

// What past seasons say about a rule (shadow.json `bar.history`): [label, meaning].
export const HISTORY = {
  held: ["History held", "Profitable over every replayed season together, and since it was found. It still has to win forward."],
  failed: ["Blocked by history", "Lost over every replayed season together, or over the seasons since it was found, so no forward record can promote it."],
  short: ["Short history", "Too few past seasons have this line, so the rule needs twice the forward bets."],
};
export const seasonsRun = (r) => Object.values(r.replay?.by_season || {}).filter((s) => s.n).length;
export const historyChip = (r) => {
  const H = HISTORY[r.bar?.history];
  return H ? h("span", { class: "hist-chip " + r.bar.history, title: H[1], text: H[0] }) : null;
};

export const ruleHref = (id) => "#paper?" + new URLSearchParams({ rule: id });

export function ruleName(D, id) {
  const r = (D.shadow?.rules || []).find((x) => x.id === id);
  return r?.name || id;
}

// "Rule: <name>" linking to that rule in Paper trades; null for EV-picker picks.
export function ruleTag(D, id) {
  if (!id) return null;
  return h("a", { class: "rule-tag", href: ruleHref(id), title: "This pick was made by a paper-tested rule. Open its record in Paper trades." },
    h("span", { class: "k", text: "Rule" }), ruleName(D, id));
}

const prevDay = (iso) => new Date(Date.parse(iso + "T12:00:00Z") - 86400000).toISOString().slice(0, 10);

// Today's paper picks and the last earlier slate's paper result.
export function paperSummary(D) {
  // Bets written long after their quote (`late`) don't count toward any record.
  const picks = (D.shadow?.picks || []).filter((p) => p.result !== "void" && !p.late);
  const day = D.meta.today;
  const todays = picks.filter((p) => p.date >= day);  // openers post the evening before
  const last = picks.map((p) => p.date).filter((d) => d < day).sort().at(-1) || null;
  const prev = last ? picks.filter((p) => p.date === last) : [];
  const count = (r) => prev.filter((p) => p.result === r).length;
  return {
    n: todays.length,
    rules: new Set(todays.map((p) => p.rule)).size,
    prev: last && {
      date: last, label: last === prevDay(day) ? "yesterday" : shortDate(last),
      w: count("W"), l: count("L"), p: count("P"), pending: prev.filter((p) => !["W", "L", "P"].includes(p.result)).length,
      units: prev.reduce((a, p) => a + (p.profit || 0), 0),
    },
  };
}

export function paperLine(D) {
  const s = paperSummary(D);
  const parts = [!s.n ? "Paper book: no open bets" : `Paper book: ${s.n} open bet${s.n === 1 ? "" : "s"} from ${s.rules} rule${s.rules === 1 ? "" : "s"}`];
  if (s.prev) {
    const graded = s.prev.w + s.prev.l + s.prev.p;
    parts.push(graded
      ? `${s.prev.label} ${s.prev.w}-${s.prev.l}${s.prev.p ? "-" + s.prev.p : ""}, ${fmt.units(s.prev.units)}${s.prev.pending ? ` (${s.prev.pending} ungraded)` : ""}`
      : `${s.prev.label} ${s.prev.pending} ungraded`);
  }
  const ready = (D.shadow?.readiness?.rules || []).map((r) => r.eta?.ready).filter(Boolean).sort()[0];
  return h("a", { class: "paper-line", href: "#paper" },
    h("span", { class: "num" }, parts.join(" · ")),
    ready ? h("small", { text: `Road to live picks: first rule reaches its bet counts ~${shortDate(ready)}` }) : null,
    h("b", { "aria-hidden": "true", text: "→" }));
}
