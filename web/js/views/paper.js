// Paper trades: the Betting desk's shadow book (site/data/shadow.json). Rules bet on
// paper, graded against the real close, until one earns promotion to real money.
import { book, cardPicks, hasCard, HISTORY, historyChip, seasonsRun, tonight } from "../rules.js";
import { stillThere } from "../advice.js";
import { myBets, tookButton } from "../mine.js";
import { standing } from "../score.js";
import { term, words } from "../terms.js";
import { road } from "../viz/road.js";
import { h, fmt, tile, tone, card, empty, segmented, shortDate, stage, etDay, tipTime, resultBadge } from "../util.js";
import { sparkline, showTip, hideTip } from "../charts.js";
import { reduced, reveal, turn } from "../motion.js";
import { forest } from "../viz/forest.js";
import { finalBar } from "../viz/livebars.js";
import { readinessPanel } from "./readiness.js";

const state = { market: "all", status: "all", watchOpen: true };
const css = (n) => `var(${n})`;
const STATUS = {
  live: ["Live", "Promoted: real picks follow this rule"],
  candidate: ["Candidate", "Held up so far; one step from promotion"],
  watch: ["Watch", "Tracked on paper; not yet evidence of an edge"],
  retired: ["Retired", "Lost over a large replay; posts no new bets"],
};
const STATUS_ORDER = { live: 0, candidate: 1, watch: 2, retired: 3 };
// What each rule's evidence flag means; the chip shows the label, the tooltip the rest.
const EVIDENCE = {
  "walk-forward": ["Walk-forward", "Replayed on a model fit only on earlier seasons, so no season grades its own fit. The thresholds may have been chosen having seen the replay."],
  holdout: ["Holdout", "Tested on replay seasons after the one the rule was found on."],
  replay: ["Replay", "Backtested on past seasons at DraftKings' prices. Only the holdout seasons (after the one it was found on) are out of sample."],
  "forward-only": ["Forward only", "No clean backtest; judged on forward results only. Any replay number is from the season the rule was found on."],
};
const ENTRY = { open: "opener", first: "first line seen", pregame: "pregame line", close: "close" };
const ENTRY_HELP = {
  open: "DraftKings' first number, bet in the pass that sees it and only while that number and price still stand.",
  first: "The latest line when the morning board is built, whatever it has moved since the open.",
  pregame: "The latest line in the last minutes before tip.",
  close: "The closing line, so its CLV is zero by construction.",
};
const OPEN_ONLY_HELP = "Posts only while our first look still equals DraftKings' opener. Games we first see after the line moved are skipped.";
const PROJECTION = { edge: "Edge projection", efficiency: "Efficiency model" };
const GRADED = new Set(["W", "L", "P"]);
const wonColor = (units) => css(units > 0 ? "--good" : units < 0 ? "--bad" : "--axis");

function record(r) {
  if (!r || !r.n) return "—";
  return `${r.w ?? 0}-${r.l ?? 0}${r.p ? "-" + r.p : ""}`;
}
const pctSigned = (x) => (x == null ? "—" : fmt.signed(x * 100, 1) + "%");
const units = (x) => (x == null ? "—" : fmt.units(x));

export function selection(p) {
  if (p.selection) return p.selection;
  const line = p.line == null ? "" : p.market === "total" ? " " + fmt.num(p.line, 1) : " " + fmt.line(p.line);
  if (p.market === "total") return (p.side === "under" ? "Under" : "Over") + line;
  const team = p.side === "home" ? p.home : p.side === "away" ? p.away : null;
  return (team || p.side || "—") + line;
}

const lineText = (p, v) => (v == null ? "—" : p.market === "total" ? fmt.num(v, 1) : fmt.line(v));

function evidenceChip(ev) {
  if (!ev) return null;
  const [label, help] = EVIDENCE[ev] || [ev, ""];
  return h("span", { class: "ev-chip " + ev, title: help, text: label });
}
const evidenceText = (ev) => (ev ? (EVIDENCE[ev] ? EVIDENCE[ev].join(": ") : ev) : null);

function statusChip(status) {
  const [label, help] = STATUS[status] || [status || "—", ""];
  return h("span", { class: "status-chip " + (status || ""), title: help, text: label });
}

// The CLV a rule is judged on: forward paper bets once there are any; until then the
// replay holdout (seasons after the one it was found on), else the whole replay.
const holdoutOf = (r) => (r.replay?.holdout?.n ? r.replay.holdout : null);
function clvSource(r) {
  if (r.live?.clv_mean != null) return ["forward", r.live];
  const ho = holdoutOf(r);
  if (ho?.clv_mean != null) return ["holdout", ho];
  if (r.replay?.clv_mean != null) return ["replay", r.replay];
  return [null, null];
}
const seasons = (x) => (x == null ? "" : Array.isArray(x) ? x.join(", ") : String(x));
// Every replay season side by side: a bar up for profit, down for loss, with its ROI and record.
function seasonBars(r) {
  const S = Object.entries(r.replay?.by_season || {}).filter(([, s]) => s.n);
  if (!S.length) return null;
  const top = Math.max(0.1, ...S.map(([, s]) => Math.min(0.4, Math.abs(s.roi || 0)))), H = HISTORY[r.bar?.history];
  return h("div", { class: "yr" },
    h("h4", { text: "Replay by season" }),
    h("p", { class: "small muted", text: `ROI per unit at the line this rule bets${S.some(([k]) => +k < 2024) ? "; seasons before 2024 have consensus closes only, graded at -110" : ""}. ${H ? `${H[0]}: ${H[1]}` : ""}` }),
    h("div", { class: "yr-row" }, S.map(([k, s]) => h("div", { class: "yr-cell", title: statsText(s) },
      h("div", { class: "yr-plot", "aria-hidden": "true" }, h("i", { class: s.roi > 0 ? "up" : "down", style: `height:${(50 * Math.min(top, Math.abs(s.roi || 0))) / top}%` })),
      h("b", { class: "num" + toneOf(s.roi), text: s.roi == null ? "—" : pctSigned(s.roi) }),
      h("small", { class: "muted num", text: record(s) }), h("small", { text: k })))));
}
const statsText = (x) => x?.n ? `${record(x)} over ${x.n} bets · ${units(x.units)} · ROI ${pctSigned(x.roi)}` +
  (x.clv_mean == null ? "" : ` · CLV ${fmt.signed(x.clv_mean, 2)}` + (x.clv_lo == null ? "" : ` (${fmt.signed(x.clv_lo, 2)} to ${fmt.signed(x.clv_hi, 2)})`)) : null;

// What the line moves were worth after the cut, if the close is fair.
const worthText = (x) => x?.worth == null ? null : `${pctSigned(x.worth)} a bet` + (x.worth_lo == null ? "" : ` (${pctSigned(x.worth_lo)} to ${pctSigned(x.worth_hi)})`);

// Mean CLV with its interval on an axis shared by every row; the dashed tick is zero.
// A replay figure (no forward bets yet) is drawn hollow and says which replay it is.
function clvCell(r, span) {
  if (r.entry === "close") return h("span", { class: "muted small", title: "A rule that bets the closing line has zero CLV by construction", text: "n/a, bets the close" });
  const [from, c] = clvSource(r);
  if (!c) return h("span", { class: "muted", text: "—" });
  const m = c.clv_mean, lo = c.clv_lo, hi = c.clv_hi;
  const at = (v) => `${(50 + (50 * Math.max(-span, Math.min(span, v))) / span).toFixed(1)}%`;
  const band = lo != null && hi != null;
  const tag = from === "forward" ? "" : from;
  return h("div", { class: "clv-cell" + (tag ? " replay" : "") },
    h("span", { class: "num" + (m > 0 ? " tone-up" : m < 0 ? " tone-down" : ""), text: fmt.signed(m, 2) }),
    h("div", { class: "ci", "aria-hidden": "true" },
      h("i", { class: "ci-zero" }),
      band ? h("i", { class: "ci-band", style: `left:${at(lo)};right:calc(100% - ${at(hi)})` }) : null,
      h("i", { class: "ci-dot", style: `left:${at(m)}` })),
    h("small", { class: "muted num", text: [band ? `${fmt.signed(lo, 2)} to ${fmt.signed(hi, 2)}` : "", tag].filter(Boolean).join(" · ") }));
}

const promoteText = (r, P) => {
  const L = r.live || {}, b = r.bar;
  if (!b) return null;
  const parts = [
    r.entry === "close" ? "CLV not required (bets the close)" : `CLV ${b.clv ? "met" : `${L.clv_n ?? 0}/${b.clv_n ?? P?.clv_n ?? "?"} bets, must be worth more than the cut`}`,
    `ROI ${b.roi ? "met" : `${L.n ?? 0}/${b.roi_n ?? P?.roi_n ?? "?"} bets, ${b.units_min == null ? "must be above 0" : `profit must pass ${fmt.units(b.units_min)}`}`}`,
    ...(b.history === "failed" ? ["blocked: its history lost"] : b.history === "short" ? ["double bar, short history"] : []),
  ];
  return parts.join(" · ") + (b.ready ? " · ready for a promotion PR" : "");
};

// Rules that fold to one line on a phone: everything short of a candidate.
const folded = (r) => r.status === "watch" || r.status === "retired";
const toneOf = (x) => (x > 0 ? " tone-up" : x < 0 ? " tone-down" : "");

function ruleRow(r, span, picks, P, veto, proj) {
  const L = r.live || {}, K = r.live_kept || {}, R = r.replay || {}, HO = holdoutOf(r);
  const mine = picks.filter((p) => p.rule === r.id);
  const pending = mine.filter((p) => !GRADED.has(p.result) && p.result !== "void" && !p.late).length;
  const vetoedN = (L.n ?? 0) - (K.n ?? 0);
  const kv = (pairs) => h("dl", {}, pairs.filter(([, v]) => v).flatMap(([t, v]) => [h("dt", { text: t }), h("dd", { text: v })]));
  const k = (text) => h("span", { class: "k", text });
  const vetoMove = veto?.[r.market];
  const mkt = h("span", { class: "chip" + (r.market === "total" ? " total" : ""), text: r.market === "total" ? "Total" : "Spread" });
  return h("details", { class: "pt-row " + (r.status || "") + (folded(r) ? " fold" : ""), id: "rule-" + r.id },
    h("summary", {},
      // Phones show watch rules as this one line until tapped: name, market, replay record and ROI.
      h("div", { class: "pt-mini", title: "Replay record and ROI, every season" },
        h("b", { text: r.name || r.id }), mkt.cloneNode(true),
        h("span", { class: "num", text: R.n ? record(R) : "—" }),
        h("span", { class: "num" + toneOf(R.roi), text: R.n ? pctSigned(R.roi) : "" })),
      h("div", { class: "pt-rule" },
        h("b", { text: r.name || r.id }),
        h("small", {}, mkt, ` at the ${ENTRY[r.entry] || r.entry}`,
          r.open_only ? h("span", { class: "oo-tag", title: OPEN_ONLY_HELP, text: "opener only" }) : null,
          evidenceChip(r.evidence), r.bar?.history === "failed" ? historyChip(r) : null)),
      h("div", { class: "pt-status" }, statusChip(r.status)),
      h("div", { class: "pt-n num" }, k("Forward"), record(L), pending ? h("small", { class: "muted", text: `+${pending} open` }) : null),
      h("div", { class: "pt-u num" + toneOf(L.n ? L.units : 0) }, k("Units"), units(L.n ? L.units : null)),
      h("div", { class: "pt-roi num" }, k("ROI"), pctSigned(L.n ? L.roi : null)),
      h("div", { class: "pt-kept num" }, k("Veto kept"), record(K),
        h("small", { class: "muted", text: L.n ? `${units(K.n ? K.units : 0)} · ${vetoedN} vetoed` : "" })),
      h("div", { class: "pt-clv" }, k("CLV (pts)"), clvCell(r, span)),
      h("div", { class: "pt-rep num" }, k("Replay"), R.n ? record(R) : "—",
        R.n ? [h("small", { class: "muted", text: pctSigned(R.roi) }), h("small", { class: "muted", text: `${seasonsRun(r)} season${seasonsRun(r) === 1 ? "" : "s"}` })] : null)),
    h("div", { class: "ol-more" },
      kv([
        ["Exact test", r.exact],
        ["Status", (STATUS[r.status] || [r.status, ""]).join(": ")],
        ["Evidence", evidenceText(r.evidence)],
        ["Entry", r.open_only ? `Opener only. ${OPEN_ONLY_HELP}` : ENTRY_HELP[r.entry] || r.entry],
        ["Forward (paper)", statsText(L) || "No graded paper bets yet"],
        ["Late, not counted", r.live_late?.n ? `${statsText(r.live_late)}. Written long after the quote, so nobody could have bet them.` : null],
        [`Forward, #5 veto applied`, L.n ? `${statsText(K) || "every bet vetoed"}${vetoMove == null ? "" : ` · skips bets the line already moved ${vetoMove}+ pts against`}` : null],
        ["Promotion bar", promoteText(r, P)],
        ["Line moves, worth after the cut", r.entry === "close" ? null : [["forward", L], ["past seasons", R]].map(([k, x]) => worthText(x) && `${k} ${worthText(x)}`).filter(Boolean).join(" · ")],
        [`Replay holdout${HO ? " (" + seasons(HO.seasons) + ")" : ""}`, statsText(HO) || (R.n ? "None: the replay covers only the season the rule was found on" : null)],
        [`Replay, all seasons${R.seasons ? " (" + seasons(R.seasons) + ")" : ""}${R.base && PROJECTION[proj] ? ", " + PROJECTION[proj].toLowerCase() : ""}`, statsText(R)],
        ["Replay #5 veto split", R.veto ? `kept ${statsText(R.veto.kept) || "none"}; vetoed ${statsText(R.veto.vetoed) || "none"}` : null],
        ["Found on", r.explore ? seasons(r.explore) : null],
        ["Source", r.source],
        ["Rule id", r.id],
      ]),
      seasonBars(r),
      R.base ? baseTable(R, proj) : null));
}

// The same rule replayed on the live projection and on the efficiency model (`base`), by season.
function baseTable(R, proj) {
  const B = R.base;
  const cell = (x) => x?.n
    ? h("td", { class: "num" },
      h("span", { class: toneOf(x.roi).trim(), text: `${pctSigned(x.roi)} ROI` }),
      h("small", { class: "muted", text: `${record(x)} · ${fmt.pct(x.win)}` }),
      x.clv_mean == null ? null : h("small", { class: "muted", text: `CLV ${fmt.signed(x.clv_mean, 2)}` }))
    : h("td", { class: "muted", text: "—" });
  const diff = (a, b) => (a?.n && b?.n
    ? h("td", { class: "num" },
      h("span", { class: toneOf(a.roi - b.roi).trim(), text: `${fmt.signed((a.roi - b.roi) * 100, 1)} pts` }),
      h("small", { class: "muted", text: a.clv_mean == null || b.clv_mean == null ? "" : `CLV ${fmt.signed(a.clv_mean - b.clv_mean, 2)}` }))
    : h("td", { class: "muted", text: "—" }));
  const keys = [...new Set([...Object.keys(R.by_season || {}), ...Object.keys(B.by_season || {})])].sort();
  const rows = [
    ...keys.map((k) => [k, R.by_season?.[k], B.by_season?.[k]]),
    ...(R.holdout?.n || B.holdout?.n ? [[`Holdout (${seasons((R.holdout || B.holdout).seasons)})`, R.holdout, B.holdout]] : []),
    ["All", R, B],
  ];
  const name = PROJECTION[proj] || "Main replay";
  return h("div", { class: "pt-base" },
    h("p", { class: "small muted", text: `${name} vs the efficiency model (base): the same rule, same games and prices, only the projection differs.` }),
    h("table", { class: "pt-base-table" },
      h("thead", {}, h("tr", {}, h("th", { text: "Season" }), h("th", { text: name }), h("th", { text: "Base" }), h("th", { text: "Difference" }))),
      h("tbody", {}, rows.map(([k, a, b]) => h("tr", { class: k === "All" ? "total" : "" },
        h("th", { scope: "row", text: k }), cell(a), cell(b), diff(a, b))))));
}

function ruleTable(rules, picks, P, veto, proj) {
  const span = Math.max(0.5, ...rules.flatMap((r) => { const c = (r.entry !== "close" && clvSource(r)[1]) || {}; return [c.clv_lo, c.clv_hi, c.clv_mean]; }).filter(Number.isFinite).map(Math.abs));
  const head = h("div", { class: "pt-head" },
    h("span", { class: "pt-rule", text: "Rule" }), h("span", { class: "pt-status", text: "Status" }),
    h("span", { class: "pt-n" }, term("forward")), h("span", { class: "pt-u" }, term("unit", "Units")),
    h("span", { class: "pt-roi" }, term("roi")), h("span", { class: "pt-kept" }, term("veto", "Veto kept")),
    h("span", { class: "pt-clv" }, term("clv"), " points, ", term("interval")),
    h("span", { class: "pt-rep" }, term("replay")));
  const row = (r) => ruleRow(r, span, picks, P, veto, proj);
  const watch = rules.filter(folded);
  if (!watch.length) return h("div", { class: "pt-list" }, head, rules.map(row));
  // Watch rules sit under a toggle. On desktop the toggle is hidden and the table runs
  // on; on phones it folds the list and each watch rule is a one-line row.
  const btn = h("button", { type: "button", class: "pt-watch-toggle", "aria-expanded": String(state.watchOpen) },
    h("span", { text: `Watch and retired (${watch.length})` }),
    h("small", { class: "muted", text: "replay record · ROI" }));
  const group = h("div", { class: "pt-watch" + (state.watchOpen ? "" : " folded") }, btn, watch.map(row));
  btn.addEventListener("click", () => {
    state.watchOpen = !state.watchOpen;
    group.classList.toggle("folded", !state.watchOpen);
    btn.setAttribute("aria-expanded", String(state.watchOpen));
  });
  return h("div", { class: "pt-list" }, head, rules.filter((r) => !folded(r)).map(row), group);
}

// Running paper units per rule, by date, from graded picks.
function runs(picks) {
  const by = new Map();
  for (const p of [...picks].sort((a, b) => a.date.localeCompare(b.date))) {
    if (!GRADED.has(p.result)) continue;
    if (!by.has(p.rule)) by.set(p.rule, new Map());
    const days = by.get(p.rule);
    const prev = [...days.values()].at(-1)?.y ?? 0;
    const cur = days.get(p.date) || { y: prev, w: 0, l: 0, pu: 0 };
    cur.y += p.profit || 0;
    cur[p.result === "W" ? "w" : p.result === "L" ? "l" : "pu"]++;
    days.set(p.date, cur);
  }
  return by;
}

function multiples(rules, picks) {
  const by = runs(picks);
  const ranked = rules.filter((r) => by.get(r.id)?.size > 1) // one day is a dot, not a line
    .sort((a, b) => (by.get(b.id).size - by.get(a.id).size) || ((b.live?.units ?? 0) - (a.live?.units ?? 0)))
    .slice(0, 6);
  if (!ranked.length) return empty("Each rule gets a running-units line after its second day of graded bets.");
  const series = ranked.map((r) => ({
    r, points: [...by.get(r.id)].map(([d, v]) => ({
      x: Date.parse(d + "T12:00:00Z"), y: v.y, label: `${v.w}-${v.l}${v.pu ? "-" + v.pu : ""} that day`,
    })),
  }));
  const ys = series.flatMap((s) => s.points.map((p) => p.y));
  const pad = Math.max(0.5, (Math.max(0, ...ys) - Math.min(0, ...ys)) * 0.08);
  const domain = [Math.min(0, ...ys) - pad, Math.max(0, ...ys) + pad];
  const grid = h("div", { class: "spark-grid" });
  const draws = [];
  for (const { r, points } of series) {
    const el = h("div", { class: "spark-plot" });
    const last = points.at(-1).y;
    grid.append(h("figure", { class: "spark-card" },
      h("figcaption", {},
        h("span", { class: "spark-key", style: `background:${wonColor(last)}` }),
        h("b", { title: r.name || r.id, text: r.name || r.id }),
        h("span", { class: "num" + (last > 0 ? " tone-up" : last < 0 ? " tone-down" : ""), text: fmt.units(last) })),
      el,
      h("small", { class: "muted", text: `${shortDate(new Date(points[0].x).toISOString().slice(0, 10))} to ${shortDate(new Date(points.at(-1).x).toISOString().slice(0, 10))}` })));
    draws.push(() => sparkline(el, {
      points, color: wonColor(last), domain, name: r.name || r.id,
      yFormat: (v) => fmt.units(v), xFormat: (v) => shortDate(new Date(v).toISOString().slice(0, 10)),
    }));
  }
  requestAnimationFrame(() => draws.forEach((d) => d()));
  return h("div", {},
    h("div", { class: "legend", style: "margin:0 0 10px" },
      h("span", {}, h("i", { style: `background:${css("--good")}` }), "Up overall"),
      h("span", {}, h("i", { style: `background:${css("--bad")}` }), "Down overall"),
      h("span", { text: "Same scale in every panel; the line is zero." })),
    grid);
}

// `D`: where to offer "I took it", on the bets worth following.
// `finals` (a pick's bar, or null) adds the final score against the number under each bet.
// Opener bets are made the evening before, so a clock time alone can read as after tip.
function postedAt(p) {
  const day = etDay(p.posted_at);
  return (day === p.date ? "" : shortDate(day) + ", ") + tipTime(p.posted_at);
}

function pickList(picks, rulesById, { showDate, now = null, minutes = 40, D = null, finals = null }) {
  const there = D && stillThere(D);
  return h("div", { class: "pt-picks" }, picks.map((p) => {
    const r = rulesById[p.rule], t = now?.get(p), bar = finals?.(p), front = D && (hasCard(D) ? p.card : ["candidate", "live"].includes(r?.status)), can = front && there(p);
    return h("div", { class: "pt-pick" },
      h("div", { class: "pt-pick-main" },
        h("b", {}, selection(p), h("small", { class: "muted", text: " " + fmt.price(p.price) })),
        h("small", { class: "muted", text: `${showDate ? shortDate(p.date) + " · " : ""}${p.matchup || `${p.away} at ${p.home}`}${p.posted_at ? " · posted " + postedAt(p) : ""}` }),
        h("small", {},
          h("span", { class: "chip" + (p.market === "total" ? " total" : ""), text: p.market === "total" ? "Total" : "Spread" }),
          " ", r?.name || p.rule,
          p.vetoed ? h("span", { class: "veto-tag", title: "The #5 guard would skip this bet: the line already moved against it", text: ` · the veto would skip it${p.move == null ? "" : `, line moved ${fmt.num(p.move, 1)}`}` }) : null,
          p.late ? h("span", { class: "late-tag", title: "Written long after its quote, so it counts toward no record", text: " · late, not counted" }) : null),
        can ? h("small", { class: can.gone ? "tone-down" : "", text: `${can.text}, checked ${tipTime(D.meta.generated)}` }) : null,
        front ? tookButton(D, p) : null),
      h("div", { class: "pt-pick-num num" },
        h("span", { class: "k", text: "Close" }), lineText(p, p.close_line),
        h("small", { class: "muted", text: p.close_price == null ? "" : " " + fmt.price(p.close_price) })),
      h("div", { class: "pt-pick-num num" + (p.clv > 0 ? " tone-up" : p.clv < 0 ? " tone-down" : "") },
        h("span", { class: "k", text: "CLV" }), p.clv == null ? "—" : fmt.signed(p.clv, 1)),
      t ? h("div", { class: "pt-pick-res" }, t.o ? resultBadge(t.o.tone) : h("span", { class: "badge" }, h("span", { class: "dot" }), { live: "Under way", next: tipTime(p.tipoff), waiting: "Awaiting score" }[t.at]),
        h("span", { class: "num", text: t.o ? (bar ? "" : `${t.sc.away}-${t.sc.home}`) : t.sc ? `${t.sc.away}-${t.sc.home}${standing(p, t.sc, minutes) ? ", " + standing(p, t.sc, minutes).toLowerCase() : ""}` : "" }))
      : h("div", { class: "pt-pick-res" }, resultBadge(p.result || "pending"),
        h("span", { class: "num" + (p.profit > 0 ? " tone-up" : p.profit < 0 ? " tone-down" : ""), text: p.profit == null ? "" : fmt.units(p.profit) })),
      bar);
  }));
}

// The last graded slate, one square per bet: filled won, hollow lost.
function lastSlate(graded, rulesById, today) {
  const days = graded.map((p) => p.date).sort(), day = days.filter((d) => d < today).at(-1) || days.at(-1); // today is still coming in
  if (!day) return null;
  const rows = graded.filter((p) => p.date === day).sort((a, b) => "WPL".indexOf(a.result) - "WPL".indexOf(b.result) || a.rule.localeCompare(b.rule));
  const n = (r) => rows.filter((p) => p.result === r).length, won = rows.reduce((a, p) => a + (p.profit || 0), 0);
  const games = new Set(rows.map((p) => p.game_id)).size;
  return card(`${shortDate(day)}, bet by bet`, `${n("W")}-${n("L")}${n("P") ? "-" + n("P") : ""} for ${fmt.units(won)} across ${rows.length} paper bet${rows.length === 1 ? "" : "s"} on ${games} game${games === 1 ? "" : "s"}.`,
    reveal(waffle(rows, rulesById, (p) => openRule(p.rule))), h("div", { class: "legend" }, h("span", {}, h("i", { class: "sq W" }), "Won"), h("span", {}, h("i", { class: "sq L" }), "Lost"), n("P") ? h("span", {}, h("i", { class: "sq P" }), "Pushed") : null));
}

// One square per graded bet, readable on hover, focus or tap.
export function waffle(rows, rulesById, open) {
  return h("div", { class: "waffle" }, rows.map((p, i) => {
    const said = { W: "Won", L: "Lost", P: "Pushed" }[p.result];
    const tip = (e) => showTip(e.clientX ? e : (({ left, bottom }) => ({ clientX: left, clientY: bottom }))(e.target.getBoundingClientRect()), [{ value: `${selection(p)} ${fmt.price(p.price)}` }, { value: p.matchup },
      { value: said, label: fmt.units(p.profit) }, { value: rulesById[p.rule]?.name || p.rule }]);
    return h("button", { type: "button", class: p.result, style: `--i:${i}`, "aria-label": `${selection(p)}, ${p.matchup}: ${said}`, onpointermove: tip, onfocus: tip, onpointerleave: hideTip, onblur: hideTip,
      onclick: () => open(p) });
  }));
}

// How many bets are still out, or how today went once none are.
function outFact(D, picks) {
  const T = tonight(D, picks), out = T.riding.length + T.waiting.length;
  return !out && T.early.length ? ["today, not graded yet", T.tally] : ["bets still out", String(out)];
}

// Today's bets: a square each, turning over as its game ends. Early answers come from the live
// score and are marked so; the record above only moves when the desk grades.
const turned = new Set();
function todayCard(D, picks, rulesById, few) {
  const box = h("section", { class: "card", id: "riding" });
  let whole = false;
  const draw = () => {
    const T = tonight(D, picks), left = T.riding.length + T.waiting.length, order = { live: 0, waiting: 1, next: 2, done: 3 };
    const rank = (p) => STATUS_ORDER[rulesById[p.rule]?.status] ?? 9;
    const rows = T.rows.filter((r) => !r.graded).sort((a, b) => order[a.at] - order[b.at] || rank(a.p) - rank(b.p) || (a.p.tipoff || "").localeCompare(b.p.tipoff || ""));
    const place = (r) => (r.o ? "WLP".indexOf(r.o.tone) : 3), tiles = [...T.rows].sort((a, b) => place(a) - place(b)).map((r) => {
      const el = h("i", { class: r.o?.tone || "wait", title: `${selection(r.p)}, ${r.p.matchup || ""}` }), key = [r.p.date, r.p.game_id, r.p.rule, r.p.market].join();
      if (r.o && !turned.has(key)) { turned.add(key); turn(el, 200 + turned.size * 45); }
      return el;
    });
    const answers = new Map(rows.filter((r) => r.o).map((r) => [r.p, r])), early = (p) => { const r = answers.get(p); return r ? finalBar(D, r.g, p, r.o.tone) : null; };
    box.replaceChildren(h("header", { class: "card-head" }, h("h3", { text: !T.rows.length ? "Riding now: 0" : T.done.length ? `Today: ${T.tally}${left ? `, ${left} still out` : ""}` : `Riding now: ${left}` }),
      h("p", { class: "muted", text: T.early.length ? "Each square turns over as its game ends. These results come from the live score. The record above moves when the desk grades them at its next update." : "Each bet turns over here when its game ends." })),
    ...(T.rows.length ? [h("div", { class: "waffle now-riding", role: "img", "aria-label": `${T.w} won, ${T.l} lost, ${left} still out` }, tiles)] : []),
    rows.length ? pickList((whole ? rows : rows.slice(0, few)).map((r) => r.p), rulesById, { showDate: false, now: new Map(rows.map((r) => [r.p, r])), minutes: D.sport.minutes, D: hasCard(D) ? null : D, finals: early }) : empty("No paper bets riding. Rules only fire when their spot comes up."),
    ...(rows.length > few && !whole ? [h("button", { type: "button", class: "btn more", text: `Show all ${rows.length}`, onclick: () => { whole = true; draw(); } })] : []));
  };
  draw();
  const onScores = () => (box.isConnected ? draw() : document.removeEventListener("scores", onScores));
  document.addEventListener("scores", onScores);
  return box;
}

// The card: the few bets one bankroll would follow, apart from the book that tests every rule.
function theCard(D, rulesById, few) {
  const mine = cardPicks(D);
  if (!mine) return null;
  const B = book(mine, D.meta.today), max = D.shadow.card.per_day, rows = [...B.open, ...[...B.graded].sort((a, b) => b.date.localeCompare(a.date))];
  const box = card("The card", `What one bankroll would bet: only our strongest rules, only at the opener, at most ${max} a day. Still on paper until it proves itself. One unit is 1% of your bankroll, so a $100 bet needs $10,000 behind it.${rows.some((p) => GRADED.has(p.result)) ? " " + BAR_KEY : ""}`,
    h("div", { class: "tiles" },
      tile("Card record", B.record, B.risked ? fmt.pct(B.w / B.risked) + " wins, 52.4% breaks even" : "nothing graded yet"),
      tile("Card units", B.graded.length ? fmt.units(B.units) : "—", "flat one-unit stakes", tone(B.graded.length ? B.units : null)),
      tile("Closing-line value", B.clv == null ? "—" : fmt.signed(B.clv, 2) + " pts", "our number against the last one", tone(B.clv)),
      tile("Most at risk in a day", `${max}u`, `${max}% of the bankroll`)),
    rows.length ? longList(rows, rulesById, few, D, barsFor(D, rows)) : empty("No bets yet. Most days have a few games these rules like, and some have none."));
  box.id = "card";
  box.style.marginBottom = "16px";
  return box;
}

// Open a rule's row in the table and bring it into view.
function openRule(id) {
  const row = document.getElementById("rule-" + id);
  if (!row) return;
  for (let up = row.parentElement; up; up = up.parentElement) if (up.tagName === "DETAILS") up.open = true;
  document.querySelector(".pt-row.focus")?.classList.remove("focus");
  row.open = true;
  row.classList.add("focus");
  row.scrollIntoView({ block: "start", behavior: reduced() ? "auto" : "smooth" });
}

export default function render(root, D, params = {}) {
  const S = D.shadow || { rules: [], picks: [] };
  // #paper?rule=<id> (from a pick's rule label or the readiness table): show every rule
  // and open that one.
  const focus = params.rule || null;
  if (focus) Object.assign(state, { market: "all", status: "all", watchOpen: true });
  const allRules = S.rules || [], allPicks = S.picks || [];
  const draw = () => {
    root.replaceChildren();
    if (!allRules.length && !allPicks.length) {
      root.append(stage("Paper trades", "The shadow book hasn't published yet. Once the Betting desk's rules start paper trading, their records, closing-line value and picks show up here."));
      return;
    }
    const set = (k) => (v) => { state[k] = v; draw(); };
    const rules = allRules.filter((r) => (state.market === "all" || r.market === state.market) && (state.status === "all" || r.status === state.status))
      .sort((a, b) => (STATUS_ORDER[a.status] ?? 9) - (STATUS_ORDER[b.status] ?? 9) || (b.live?.units ?? 0) - (a.live?.units ?? 0) ||
        (b.replay?.roi ?? -9) - (a.replay?.roi ?? -9));
    const ids = new Set(rules.map((r) => r.id));
    const rulesById = Object.fromEntries(allRules.map((r) => [r.id, r]));
    const picks = allPicks.filter((p) => ids.has(p.rule) || (!rulesById[p.rule] && (state.market === "all" || p.market === state.market) && state.status === "all"));
    // The record is bets written while their quote stood. Late rows stay listed, uncounted.
    const B = book(picks, D.meta.today), graded = B.graded;
    const statuses = ["live", "candidate", "watch", "retired"].filter((s) => allRules.some((r) => r.status === s));

    const go = (id) => () => { const el = document.getElementById(id); for (const d of el?.querySelectorAll(":scope > details") || []) d.open = true; el?.scrollIntoView({ block: "start", behavior: reduced() ? "auto" : "smooth" }); };
    const R = S.readiness, P = S.promote || { clv_n: 60, roi_n: 200 };
    const court = h("div", { class: "road-host" }), names = Object.fromEntries(allRules.map((r) => [r.id, r.name || r.id]));
    const onFloor = (R?.rules || []).filter((r) => state.market === "all" || r.market === state.market);
    const top = stage("Paper trades", "Every rule bets pretend units at real DraftKings prices, until one earns real money. This is the test of all of them, not a list to follow. A bet several rules made counts once.",
      [["test record", B.record], ["paper units", graded.length ? fmt.units(B.units) : "—"], outFact(D, picks)],
      h("nav", { class: "leaps", "aria-label": "On this page" }, [...(cardPicks(D) ? [["card", "The card"]] : []), ["results", "Results"], ["riding", "Today's bets"], ["road", "Road to live"], ["worth", "What moves are worth"], ["replay", "Past seasons"], ["all-rules", `All ${rules.length} rules`]].map(([id, text]) => h("button", { type: "button", onclick: go(id), text }))),
      h("h3", { text: "The road to live" }),
      h("p", { class: "sub", text: "Each ball is a candidate rule, rolling toward the rim as its graded paper bets add up. Reaching it only means there's enough evidence to judge. A ring marks a test already passed." }),
      court);
    top.classList.add("plain");
    const few = innerWidth < 700 ? 4 : 6, followed = theCard(D, rulesById, few);
    root.append(...(followed ? [followed] : []), myBets(D), top);
    const last = top.querySelector(".facts > :last-child"), recount = () => {
      if (!top.isConnected) return document.removeEventListener("scores", recount);
      const [label, value] = outFact(D, picks);
      last.replaceChildren(h("dt", { text: label }), h("dd", { text: value }));
    };
    document.addEventListener("scores", recount);
    requestAnimationFrame(() => road(court, onFloor.sort((a, b) => b.n / (b.bar?.roi_n || 200) - a.n / (a.bar?.roi_n || 200)), { P, name: (r) => names[r.id] || r.id, open: (r) => openRule(r.id) }));

    root.append(h("div", { class: "filters" },
      segmented([["all", "All markets"], ["spread", "Spread"], ["total", "Total"]], state.market, set("market")),
      segmented([["all", "All rules"], ...statuses.map((s) => [s, STATUS[s][0]])], state.status, set("status"))));
    root.append(h("div", { class: "tiles" },
      tile("Win rate", B.risked ? fmt.pct(B.w / B.risked) : "—", "52.4% breaks even"),
      tile("Return", B.risked ? pctSigned(B.units / B.risked) : "—", "per unit staked, flat 1u bets", tone(B.risked ? B.units : null)),
      tile("Closing-line value", B.clv == null ? "—" : fmt.signed(B.clv, 2) + " pts", "our number against the last one", tone(B.clv)),
      B.late ? tile("Set aside as late", String(B.late), "written after the quote had gone") : null));
    root.append(words("clv", "worth", "roi", "replay", "holdout", "forward", "veto", "opener", "interval", "unit", "edge", "bar"));

    const recent = picks.filter((p) => GRADED.has(p.result)).sort((a, b) => b.date.localeCompare(a.date) || (b.posted_at || "").localeCompare(a.posted_at || "")).slice(0, 24);
    root.append(h("div", { class: "grid", id: "results", style: "margin-bottom:16px;grid-template-columns:minmax(0,1fr)" },
      todayCard(D, picks, rulesById, few),
      lastSlate(graded, rulesById, D.meta.today),
      card("Recently graded", recent.length ? "Newest first. " + BAR_KEY : null,
        recent.length ? longList(recent, rulesById, few, null, barsFor(D, recent)) : empty("Nothing graded yet. Results land in the hours after each game.")),
      card("Running units by rule", "Paper profit at 1 unit a bet, one point per day. The six rules with the longest records.", multiples(rules, picks.filter((p) => !p.late && GRADED.has(p.result))))));

    if (S.readiness || allRules.length) root.append(readinessPanel(S, D));

    const past = stage("How the rules did in past seasons", "Return per unit over every season that has the line a rule bets, with its 95% range. Bright rules clear break-even with the whole range. Many rules were tried, so a few would do that by luck. The forward record decides.", null,
      forest(rules, (r) => openRule(r.id)),
      h("div", { class: "legend" }, h("span", {}, h("i", { class: "box", style: "background:var(--good)" }), "Made money"), h("span", {}, h("i", { class: "box", style: "background:var(--bad)" }), "Lost money"),
        h("span", {}, h("i", { class: "box hollow" }), "Short history, or only the seasons it was found on")));
    past.classList.add("plain", "second");
    past.id = "replay";
    root.append(past);

    const worth = forest(rules, (r) => openRule(r.id), { kind: "worth", fair: S.worth_fair });
    if (worth.querySelector(".forest")) {
      const both = (r) => Object.values(r.replay?.by_season || {}).every((x) => x.worth_lo > 0);
      const pays = rules.filter((r) => r.entry === "open" && (S.worth_fair || []).includes(r.market) && r.replay?.worth_lo > 0 && both(r)).length;
      const moves = stage("Does the line move enough to pay?", "Our opener rules bet a number that tends to move their way. This is what those moves were worth in past seasons after DraftKings' cut, if the final number is fair. It settles far faster than wins and losses.", null, worth,
        h("p", { class: "sub", style: "margin-top:14px", text: `${pays ? `${pays} rule${pays === 1 ? "" : "s"} in a market where the final number passed our fairness test ${pays === 1 ? "clears" : "clear"} the cut in every season.` : "No rule clears the cut every season in a market where the final number passed our fairness test."}` }),
        h("div", { class: "legend" }, h("span", {}, h("i", { class: "box", style: "background:var(--good)" }), "Worth more than the cut"), h("span", {}, h("i", { class: "box", style: "background:var(--bad)" }), "Worth less"), h("span", {}, h("i", { class: "box hollow" }), "Rough guide: the final number isn't fair enough in this market")));
      moves.classList.add("plain", "second");
      moves.id = "worth";
      past.before(moves);
    }

    root.append(h("section", { class: "card", id: "all-rules" },
      h("header", { class: "card-head" }, h("h3", { text: "Every rule, line by line" }), h("p", { class: "muted", text: "Open a rule for its exact test and its record season by season." })),
      h("details", { class: "fold-more rules-all", open: Boolean(focus) }, h("summary", { text: `Show the ${rules.length} rule${rules.length === 1 ? "" : "s"}` }),
        S.promote ? h("p", { class: "small muted", style: "margin:0 0 8px", text: `To be considered for real money, a rule needs line moves clearly worth more than DraftKings' cut on ${P.clv_n}+ forward bets and a profit on ${P.roi_n}+. Rules that bet the close have no closing-line test, so their profit must also beat normal luck by one standard error.${S.promote_short ? ` Rules with under ${S.history_seasons} seasons of history need ${S.promote_short.clv_n} and ${S.promote_short.roi_n}. A rule that lost over its whole history, or since it was found, can't be promoted.` : ""}` }) : null,
        rules.length ? ruleTable(rules, picks, S.promote, S.veto_move, S.replay_projection) : empty("No rules match these filters."))));
  };
  draw();
  if (focus) setTimeout(() => openRule(focus), 60); // after the router's scroll to the top
  if (params.see) setTimeout(() => document.getElementById(params.see)?.scrollIntoView({ block: "start" }), 60);
}

// The small final-score bar for each graded bet in a list; a bet still out has none.
const BAR_KEY = "The bar is the final score and the tick is the number we bet. Green won, red lost.";
function barsFor(D, picks) {
  const key = (p) => p.date + ":" + p.game_id, wanted = new Set(picks.map(key)), games = new Map();
  for (const g of D.games) if (wanted.has(g.date + ":" + g.id)) games.set(g.date + ":" + g.id, g);
  return (p) => (GRADED.has(p.result) ? finalBar(D, games.get(key(p)), p) : null);
}

// A few at first, the rest on request.
function longList(picks, rulesById, n, D = null, finals = null) {
  const box = h("div", {}, pickList(picks.slice(0, n), rulesById, { showDate: true, D, finals }));
  if (picks.length > n) box.append(h("button", { type: "button", class: "btn more", text: `Show all ${picks.length}`, onclick: () => box.replaceChildren(pickList(picks, rulesById, { showDate: true, D, finals })) }));
  return box;
}
