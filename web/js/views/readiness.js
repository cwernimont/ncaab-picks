// "Road to live picks": the top of Paper trades, rendered from shadow.json `readiness`
// (quant/betting/shadow.py `readiness`). What the owner checks daily before any rule bets
// real money: the go-live checklist from lab/findings/2026-12-19-edge-rules.md, the opener
// share (#28), and each candidate rule's distance from the promotion bar.
import { h, fmt, shortDate } from "../util.js";
import { reveal } from "../motion.js";
import { ruleHref, historyChip } from "../rules.js";
import { term } from "../terms.js";

const OPENER_TARGET = 0.8;
const pctSigned = (x) => (x == null ? "—" : fmt.signed(x * 100, 1) + "%");
const toneOf = (x) => (x > 0 ? " tone-up" : x < 0 ? " tone-down" : "");
const marketChip = (m) => h("span", { class: "chip" + (m === "total" ? " total" : ""), text: m === "total" ? "Total" : "Spread" });
const plural = (n, w) => `${n} ${w}${n === 1 ? "" : "s"}`;
const day = (iso, end) => shortDate(iso) + (end && iso > end ? ", " + iso.slice(0, 4) : "");
const issueLink = (D) => `https://github.com/cwernimont/${D.sport.repo}/issues${D.sport.id === "ncaab" ? "/28" : ""}`;

// A checklist mark: done, still to do, or the owner's call. Text label, never color alone.
const MARK = { done: ["✓", "Done"], todo: ["○", "Not yet"], owner: ["◇", "Owner's call"] };
function check(state, title, ...detail) {
  const [icon, label] = MARK[state];
  return h("li", { class: "rd-check " + state },
    h("span", { class: "rd-mark", "aria-hidden": "true", text: icon }),
    h("div", {},
      h("b", { text: title }), h("span", { class: "rd-state", text: label }),
      h("p", {}, ...detail)));
}

// Opener share: the fraction of our first looks still at DraftKings' opener; target 80%.
function gauge(market, x) {
  const v = x?.at_open;
  const met = v != null && v >= OPENER_TARGET;
  return h("div", { class: "rd-gauge" },
    h("div", { class: "rd-gauge-head" }, marketChip(market),
      h("b", { class: "num", text: v == null ? "—" : fmt.pct(v, 0) }),
      h("small", { class: "muted", text: x?.n ? `of ${x.n} first looks` : "no first looks yet" })),
    h("div", { class: "rd-meter", role: "meter", "aria-valuemin": "0", "aria-valuemax": "100", "aria-valuenow": v == null ? null : Math.round(v * 100),
      "aria-label": `${market} opener share, target ${OPENER_TARGET * 100}%` },
      h("i", { class: "wide rd-fill " + market, style: `width:${v == null ? 0 : Math.min(100, v * 100)}%` }),
      h("i", { class: "rd-target", style: `left:${OPENER_TARGET * 100}%`, title: `Target ${OPENER_TARGET * 100}%` })),
    h("small", { class: "rd-gauge-foot" + (met ? " tone-up" : "") },
      met ? "At target" : v == null ? "Target 80%+" : `${fmt.pct(OPENER_TARGET - v, 0)} short of the 80% target`));
}

// Progress toward a bet count: graded bets solid, open bets (not graded yet) light.
function progress(label, have, pending, bar, met, eta, end) {
  const after = eta && end && eta > end;
  const done = Math.min(have, bar), open = Math.min(pending, bar - done);
  const pct = (k) => `${((100 * k) / bar).toFixed(1)}%`;
  return h("div", { class: "rd-prog" },
    h("div", { class: "rd-prog-head" },
      h("span", { class: "k", text: label }),
      h("b", { class: "num", text: `${have}/${bar}` }),
      met ? h("span", { class: "rd-met", text: "✓ bar met" }) : null),
    h("div", { class: "rd-track", role: "progressbar", "aria-valuemin": "0", "aria-valuemax": String(bar), "aria-valuenow": String(Math.min(have, bar)), "aria-label": `${label}: ${have} of ${bar} bets` },
      h("i", { class: "wide rd-done", style: `width:${pct(done)}` }),
      open > 0 ? h("i", { class: "rd-open", style: `left:${pct(done)};width:${pct(open)}` }) : null),
    h("small", { class: "muted num", text: have >= bar ? (met ? "" : "count reached") : eta ? `${after ? "next season · " : ""}~${day(eta, end)}` : "not this season" }));
}

function clvMini(r, span) {
  if (r.entry === "close") return h("span", { class: "muted small", text: "n/a, bets the close" });
  if (r.clv_mean == null) return h("span", { class: "muted small", text: "no closes yet" });
  const at = (v) => `${(50 + (50 * Math.max(-span, Math.min(span, v))) / span).toFixed(1)}%`;
  const band = r.clv_lo != null && r.clv_hi != null;
  return h("div", { class: "clv-cell" },
    h("span", { class: "num" + toneOf(r.clv_mean), text: fmt.signed(r.clv_mean, 2) }),
    h("div", { class: "ci", "aria-hidden": "true" },
      h("i", { class: "ci-zero" }),
      band ? h("i", { class: "ci-band", style: `left:${at(r.clv_lo)};right:calc(100% - ${at(r.clv_hi)})` }) : null,
      h("i", { class: "ci-dot", style: `left:${at(r.clv_mean)}` })),
    h("small", { class: "muted num", text: band ? `${fmt.signed(r.clv_lo, 2)} to ${fmt.signed(r.clv_hi, 2)} · ${r.clv_n} bets` : `${r.clv_n} bet${r.clv_n === 1 ? "" : "s"}, too few for an interval` }));
}

// The forward bets this rule needs: double when its history is short.
const need = (r, P) => ({ clv_n: r.bar?.clv_n ?? P.clv_n, roi_n: r.bar?.roi_n ?? P.roi_n });

function ruleRow(r, meta, span, P, end) {
  const name = meta?.name || r.id;
  const ready = r.bar?.ready;
  const eta = r.eta?.ready;
  return h("div", { class: "rd-row" + (ready ? " ready" : "") },
    h("div", { class: "rd-rule" },
      h("a", { href: ruleHref(r.id), text: name }),
      h("small", {}, marketChip(r.market),
        meta?.open_only ? h("span", { class: "oo-tag", text: "opener only" }) : null,
        r.listed ? h("span", { class: "status-chip live", text: "Listed" }) : null, historyChip(r)),
      h("small", { class: "muted num", text: `${r.posted} posted · ${r.pending} open · ~${fmt.num(r.per_week, 0)}/wk (${r.rate_from === "forward" ? "forward pace" : "replay pace"})` })),
    progress("CLV bar", r.clv_n, r.pending, need(r, P).clv_n, r.bar?.clv, r.eta?.clv, end),
    progress("ROI bar", r.n, r.pending, need(r, P).roi_n, r.bar?.roi, r.eta?.roi, end),
    h("div", { class: "rd-clv" }, h("span", { class: "k", text: "Forward CLV · 95%" }), clvMini(r, span)),
    h("div", { class: "rd-roi num" }, h("span", { class: "k", text: "ROI" }),
      h("b", { class: toneOf(r.n ? r.roi : 0).trim(), text: r.n ? pctSigned(r.roi) : "—" }),
      h("small", { class: "muted", text: r.n ? `${fmt.units(r.units)} · ${plural(r.n, "bet")}` : "no graded bets" })),
    h("div", { class: "rd-eta num" + (ready ? " tone-up" : "") }, h("span", { class: "k", text: "Ready" }),
      h("b", { text: ready ? "Ready" : eta ? day(eta, end) : "—" }),
      h("small", { class: "muted", text: ready ? "for a promotion PR" : r.bar?.history === "failed" ? "blocked by history" : r.after_season ? "after this season" : eta ? "bet count only" : "not within 400 days" })));
}

export function readinessPanel(S, D) {
  const R = S.readiness;
  const head = (sub) => h("header", { class: "card-head" },
    h("h3", { text: "Road to live picks" }), h("p", { class: "muted", text: sub }));
  if (!R) {
    return h("section", { class: "card rd" }, head("What has to be true before a rule bets real money."),
      h("div", { class: "empty" }, h("p", { text: "The Betting desk's readiness report hasn't published yet. It appears here after the next pipeline run." })));
  }
  const P = S.promote || { clv_n: 60, roi_n: 200 };
  const meta = Object.fromEntries((S.rules || []).map((r) => [r.id, r]));
  const rows = [...(R.rules || [])].sort((a, b) => (b.bar?.ready - a.bar?.ready) || (a.eta?.ready || "9").localeCompare(b.eta?.ready || "9") || b.clv_n - a.clv_n);
  const live = !R.picks_paused && (R.live_rules || []).length > 0;
  const op = R.opener || {};
  const openerMet = ["spread", "total"].every((m) => (op[m]?.at_open ?? 0) >= OPENER_TARGET);
  const closest = [...rows].sort((a, b) => b.clv_n / need(b, P).clv_n - a.clv_n / need(a, P).clv_n)[0];
  const clvMet = rows.filter((r) => r.bar?.clv).length, roiMet = rows.filter((r) => r.bar?.roi).length;
  const countMet = rows.filter((r) => r.clv_n >= need(r, P).clv_n).length, short = S.promote_short;
  const params = D.meta.params || {};
  const firstReady = rows.find((r) => r.eta?.ready);
  const name = (r) => meta[r.id]?.name || r.id;

  const status = h("div", { class: "rd-status " + (live ? "live" : "paused") },
    h("b", { text: live ? `Live: ${plural(R.live_rules.length, "rule")} betting real money` : "Picks paused · paper only, no money" }),
    h("span", { text: live
      ? R.live_rules.map((id) => meta[id]?.name || id).join(", ")
      : firstReady
        ? `First rule with enough bets: ${name(firstReady)}, ~${day(firstReady.eta.ready, R.season_end)}. Dates count bets only; whether CLV and ROI hold is what the record shows.`
        : "No candidate rule reaches its bet counts this season at the current pace." }));

  const checklist = h("ol", { class: "rd-checks" },
    check(openerMet ? "done" : "todo", "Opener capture is live",
      `Spread ${op.spread?.at_open == null ? "—" : fmt.pct(op.spread.at_open, 0)}, total ${op.total?.at_open == null ? "—" : fmt.pct(op.total.at_open, 0)} of first looks at DraftKings' opener over the last ${op.days ?? 7} slates. Needs 80%+ for a week (`,
      h("a", { href: issueLink(D), target: "_blank", rel: "noopener", text: D.sport.id === "ncaab" ? "#28" : "issues" }), ")."),
    check(countMet ? "done" : "todo", `${P.clv_n}+ forward bets${short ? `, ${short.clv_n}+ with a short history` : ""}`,
      countMet ? `${plural(countMet, "rule")} past the count of graded bets with a close.`
        : closest ? `Closest: ${name(closest)}, ${closest.clv_n} of ${need(closest, P).clv_n}${closest.eta?.clv ? `, ~${day(closest.eta.clv, R.season_end)}` : ""}.` : "No candidate rules yet."),
    check(clvMet && roiMet && rows.some((r) => r.bar?.ready) ? "done" : "todo", "Beats the closing line for sure, and turns a profit",
      `Line moves worth more than DraftKings' cut (the whole 99% range, a little wider than the 95% drawn below): ${clvMet} of ${rows.length} rules. Profit on ${P.roi_n}+ bets${short ? ` (${short.roi_n}+ with a short history)` : ""}: ${roiMet} of ${rows.length}. The owner may accept closing-line value alone for a rule.`),
    check("owner", "Sizing and daily cap settled",
      `Now ${params.max_units ?? 1}u flat a pick${params.max_plays_per_day ? `, at most ${params.max_plays_per_day} picks a day` : ""}. Going live settles both.`),
    check(live ? "done" : "todo", "The owner names the rules and switches picks on",
      `${(R.live_rules || []).length ? `Switched on: ${R.live_rules.map((id) => meta[id]?.name || id).join(", ")}` : "No rule is switched on for real money"}, and picks are ${R.picks_paused ? "paused" : "on"}. Only a person makes this change.`));

  const span = Math.max(0.5, ...rows.flatMap((r) => [r.clv_lo, r.clv_hi, r.clv_mean]).filter(Number.isFinite).map(Math.abs));
  const table = rows.length
    ? h("div", { class: "rd-rows" },
      h("div", { class: "rd-head" },
        h("span", { text: "Candidate rule" }), h("span", {}, "Bets for ", term("clv")), h("span", {}, "Bets for ", term("roi")),
        h("span", {}, term("clv", "CLV"), " so far, ", term("interval")), h("span", { class: "r", text: "ROI" }), h("span", { class: "r", text: "Ready" })),
      rows.map((r) => ruleRow(r, meta[r.id], span, P, R.season_end)))
    : h("div", { class: "empty" }, h("p", { text: "No candidate rules yet. A rule joins this list once its replay holds up; it then needs forward paper bets." }));

  for (const el of [table, ...checklist.children]) reveal(el);
  return h("section", { class: "card rd", id: "road" },
    head(`What has to be true before a rule bets real money. As of ${shortDate(R.asof)}; the season ends ${shortDate(R.season_end)}.`),
    status, h("details", { class: "fold-more" }, h("summary", { text: "The checklist, and every candidate's numbers" }),
    h("div", { class: "rd-top" },
      h("div", {}, h("h4", { text: "Go-live checklist" }), checklist),
      h("div", { class: "rd-opener" },
        h("h4", { text: "Opener share" }),
        h("p", { class: "small muted", text: "Share of our first looks still at DraftKings' opener, last 7 slates. The edge lives at the open." }),
        reveal(h("div", {}, gauge("spread", op.spread), gauge("total", op.total))))),
    h("h4", { class: "rd-sub", text: "Each candidate's distance from the bar" }),
    h("div", { class: "legend rd-legend" },
      h("span", {}, h("i", { class: "rd-key done" }), "graded bets"),
      h("span", {}, h("i", { class: "rd-key open" }), "open bets, not graded yet"),
      h("span", { text: "Dates assume the current bet pace." })),
    table));
}
