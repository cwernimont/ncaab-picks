// Scoreboard: are we sharp? Every paper bet against the last number before tip, the rules ranked by it, and
// what a rule must show before real money (site/data/shadow.json, quant/betting/shadow.py `sharpness`).
import { book, confidenceWords, confident, GRADES, gradeChip, HISTORY, historyChip, seasonsRun } from "../rules.js";
import { info, term, words } from "../terms.js";
import { verdictPanel } from "../viz/verdicts.js";
import { road } from "../viz/road.js";
import { earlyBets, ladder, moneyChart, ranges, splitBar, splitChart, verdict, winsChart } from "../viz/sharp.js";
import { h, fmt, tone, card, empty, segmented, shortDate, stage } from "../util.js";
import { sparkline } from "../charts.js";
import { reduced } from "../motion.js";
import { forest } from "../viz/forest.js";
import { readinessPanel } from "./readiness.js";

const state = { market: "all", status: "all", watchOpen: true, open: new Set() };
const css = (n) => `var(${n})`;
const STATUS = {
  live: ["Live", "Promoted: real picks follow this rule"],
  candidate: ["Candidate", "Held up so far; one step from promotion"],
  watch: ["Watch", "Tracked on paper; not yet evidence of an edge"],
  retired: ["Retired", "Hundreds of past bets say it doesn't pay; posts no new bets"],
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
      h("div", { class: "pt-status" }, statusChip(r.status), ["few", "na"].includes(r.bar?.sharp) ? null : gradeChip(r)),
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
        ["Against the closing line", GRADES[r.bar?.sharp]?.join(": ")],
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
    .slice(0, 4);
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

// The long studies under the results: one line each, drawn when opened,
// since a chart needs its width. What was opened stays open when a filter redraws the page.
function tuck(id, title, build) {
  const el = h("details", { class: "card fold-card tuck", id }, h("summary", { text: title }));
  const fill = () => { state.open[el.open ? "add" : "delete"](id); if (el.open && el.children.length === 1) el.append(...build()); };
  el.addEventListener("toggle", fill);
  if (state.open.has(id)) el.open = true;
  return el;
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
  const S = D.shadow || {}, all = S.rules || [], names = Object.fromEntries(all.map((r) => [r.id, r.name || r.id]));
  // #sharp?rule=<id>, from a bet's rule label: show every rule and open that one.
  const focus = params.rule || null;
  if (focus) Object.assign(state, { market: "all", status: "all", watchOpen: true });
  if (!all.length) return root.append(stage("Scoreboard", "Nothing to score yet. Once the rules start betting on paper, every bet is measured here against the last number before tip."));
  // The bets we trust most come first; everything below is the full record.
  if (S.confidence) {
    const T = confidenceWords(D), { X: Y } = T, B = book(confident(D), D.meta.today), A = verdict(Y.all, Y.min), past = Y.past && ["spread", "total"].filter((m) => Y.past[m]).map((m) => [m === "spread" ? "Spreads, past" : "Totals, past", { ...Y.past[m], clv_n: Y.past[m].n }]);
    root.append(h("section", { class: "stage sharp-top", id: "confident" },
      h("div", { class: "stage-head" }, h("div", {}, h("h2", {}, "Higher confidence", info("Higher confidence", T.how)), h("p", { class: "answer", "data-tone": A.tone, text: A.answer }), h("p", { text: T.rule })),
        h("dl", { class: "facts" }, [["live record", B.graded.length ? B.record : "0-0"], ["paper units", B.graded.length ? fmt.units(B.units) : "0.0u", B.graded.length ? tone(B.units) : ""], ["bets still out", String(B.open.length)]].map(([k, v, c]) => h("div", {}, h("dt", { text: k }), h("dd", { class: c ? "tone-" + c : "", text: v }))))),
      ranges([...(past || []), ["Live", Y.all]], Y.min), h("p", { class: "small muted", text: T.look })));
  }
  const judged = verdictPanel(S);
  if (judged) root.append(judged);
  const V = verdict(S.sharp?.all, S.sharp?.min), X = S.sharp?.all;
  const pct = (x) => (x == null ? "—" : fmt.signed(x * 100, 1) + "%");
  root.append(h("section", { class: "stage sharp-top" },
    h("div", { class: "stage-head" }, h("div", {}, h("h2", {}, S.confidence ? "Every test bet: are we sharp?" : "Are we sharp?", info("Are we sharp?", "A sharp bettor gets a better number than the last one before tip, by enough to pay the book's cut. We measure every paper bet that way. A bet several rules made counts once, and rules that bet the last number itself are left out.")), h("p", { class: "answer", "data-tone": V.tone, text: V.answer }), h("p", { text: V.why })),
      X?.clv_n ? h("dl", { class: "facts" }, [["paper bets", String(X.clv_n)], ["points better than the close", fmt.signed(X.clv_mean, 2), tone(X.clv_mean)], ["a bet, after the cut", pct(X.worth), tone(X.worth)]].map(([k, v, c]) => h("div", {}, h("dt", { text: k }), h("dd", { class: c ? "tone-" + c : "", text: v })))) : null),
    X?.clv_n ? splitBar([X.beat, X.tied, X.behind]) : null,
    X?.clv_n ? h("details", { class: "fold-more" }, h("summary", { text: "Spreads and totals apart" }), h("p", { class: "small muted", text: "What a bet was worth after the cut, with its 95% range." }), ranges([["Every bet", X], ["Spreads", S.sharp.spread], ["Totals", S.sharp.total]], S.sharp.min)) : null));

  const charts = h("div", { id: "charts" }), rest = h("div");
  root.append(charts, rest);
  // One chart leads. On a phone the others wait behind a line each.
  const draws = (bets, plot, whole) => {
    const lead = card("Paper units over time", ["What we made, next to what the closing line says we should have.", `The ${bets.length} bets made before the closing line. The gap between the two lines is luck, good or bad.${whole ? ` Bets that waited for the closing line aren't here; with them the test stands at ${fmt.units(whole.units)}.` : ""}`],
      h("div", { class: "legend key" }, h("span", {}, h("i", { style: "background:var(--series-1)" }), "Really made"), h("span", {}, h("i", { style: "background:var(--ink-3)" }), "Expected")), plot(moneyChart));
    const more = [["Our number against the closing number", "Points better or worse than the last line before tip.", () => plot(splitChart)],
      ["Do we win when we beat it?", ["Win rate by how the bet did against the closing number.", "The dashed line is break-even at 52.4%. The thin lines are 95% ranges."], () => plot(winsChart)],
      ["Units by rule", "The rules with the longest records.", () => multiples(all.filter((r) => state.market === "all" || r.market === state.market), (S.picks || []).filter((p) => !p.late && GRADED.has(p.result)))]];
    if (innerWidth < 700) return h("div", { class: "charts" }, lead, ...more.map(([t, sub, build], i) => tuck("chart" + i, t, () => [h("p", { class: "muted small", text: [sub].flat()[0] }), build()])));
    return h("div", { class: "grid g2 charts" }, lead, ...more.map(([t, sub, build]) => card(t, sub, build())));
  };
  const drawCharts = () => {
    const bets = earlyBets(S.picks || [], state.market), plot = (fn) => { const el = h("div", { class: "plot" }); requestAnimationFrame(() => fn(el, bets)); return el; };
    const whole = book((S.picks || []).filter((p) => state.market === "all" || p.market === state.market), D.meta.today), rest0 = whole.graded.length > bets.length ? whole : null;
    const few = bets.length && bets.length < 100 ? `Only ${bets.length} bets so far, so any of these can still be luck.` : null;
    charts.replaceChildren(h("div", { class: "filters" }, segmented([["all", "All bets"], ["spread", "Spreads"], ["total", "Totals"]], state.market, (v) => { state.market = v; drawCharts(); drawRest(); }), few ? h("span", { class: "sample", text: few }) : null),
      ...(bets.length ? [draws(bets, plot, rest0)] : [empty("Charts start with the first graded bet that has a closing number.")]));
  };
  const drawRest = () => {
    const rules = all.filter((r) => (state.market === "all" || r.market === state.market) && (state.status === "all" || r.status === state.status))
      .sort((a, b) => (STATUS_ORDER[a.status] ?? 9) - (STATUS_ORDER[b.status] ?? 9) || (b.live?.units ?? 0) - (a.live?.units ?? 0) || (b.replay?.roi ?? -9) - (a.replay?.roi ?? -9));
    const P = S.promote || { clv_n: 60, roi_n: 200 }, Q = S.promote_short, inMarket = all.filter((r) => state.market === "all" || r.market === state.market);
    const onFloor = (S.readiness?.rules || []).filter((r) => state.market === "all" || r.market === state.market);
    const moved = inMarket.some((r) => r.entry === "open" && r.replay?.worth_lo != null);
    const parts = [h("section", { class: "card", id: "ranking" }, h("header", { class: "card-head" }, h("h3", {}, "Rules, sharpest first", info("Rules, sharpest first", `Ranked by what each rule's bets were worth against the closing line after the cut, judged by the low end of the range so a short streak can't lead. Under ${S.sharp?.min ?? 20} bets a rule isn't graded.`)), h("p", { class: "muted", text: "Right of the line pays. Tap a rule for its record." })), ladder(inMarket, (r) => openRule(r.id))),
      tuck("bar", "How a rule earns real money", () => [h("p", { class: "muted", text: "All three, on bets made before the games were played. Then a person decides." }),
        h("ol", { class: "score-steps" }, [["Beat the closing line", `Its numbers must be better than the closing ones, by enough to pay the cut, on ${P.clv_n} or more bets. This is the sharp test, and it comes first.`],
          ["Make money", `A profit at real prices on ${P.roi_n} or more bets. Profit alone doesn't move a rule up when the closing line says it was luck.`],
          ["Survive the past", `A rule that lost over past seasons can't pass. One with under ${S.history_seasons ?? 3} seasons of history needs ${Q?.clv_n ?? 120} and ${Q?.roi_n ?? 400} bets instead.`]].map(([t, x]) => h("li", {}, h("b", { text: t }), h("p", { text: x })))),
        h("p", { class: "small muted", text: "A rule that bets the closing number itself has nothing later to beat, so its profit must also pass a standard error above zero." })]),
      tuck("road", "The road to live", () => {
        const court = h("div", { class: "road-host" }), ready = S.readiness || all.length ? readinessPanel(S, D) : null;
        const floor = stage("The road to live", "Each ball is a candidate rule, rolling toward the rim as its graded paper bets add up. Reaching it only means there's enough evidence to judge. A ring marks a test already passed.", null, court);
        floor.classList.add("plain", "second");
        ready?.removeAttribute("id");
        requestAnimationFrame(() => road(court, onFloor.sort((a, b) => b.n / (b.bar?.roi_n || 200) - a.n / (a.bar?.roi_n || 200)), { P, name: (r) => names[r.id] || r.id, open: (r) => openRule(r.id) }));
        return [floor, ready].filter(Boolean);
      })];
    // Line moves are judged only where some rule has them.
    if (moved) parts.push(tuck("worth", "Did openers move enough to pay in past seasons?", () => {
      const pays = inMarket.filter((r) => r.entry === "open" && (S.worth_fair || []).includes(r.market) && r.replay?.worth_lo > 0 && Object.values(r.replay?.by_season || {}).every((x) => x.worth_lo > 0)).length;
      const moves = stage("Did openers move enough to pay in past seasons?", "What the opener rules' line moves were worth in past seasons after DraftKings' cut, if the final number is fair.", null, forest(inMarket, (r) => openRule(r.id), { kind: "worth", fair: S.worth_fair }),
        h("p", { class: "sub", style: "margin-top:14px", text: `${pays ? `${pays} rule${pays === 1 ? "" : "s"} in a market where the final number passed our fairness test ${pays === 1 ? "clears" : "clear"} the cut in every season.` : "No rule clears the cut every season in a market where the final number passed our fairness test."}` }),
        h("div", { class: "legend" }, h("span", {}, h("i", { class: "box", style: "background:var(--good)" }), "Worth more than the cut"), h("span", {}, h("i", { class: "box", style: "background:var(--bad)" }), "Worth less"), h("span", {}, h("i", { class: "box hollow" }), "Rough guide: the final number isn't fair enough in this market")));
      moves.classList.add("plain", "second");
      return [moves];
    }));
    parts.push(tuck("replay", "How the rules did in past seasons", () => {
      const past = stage("How the rules did in past seasons", "Return per unit over every season that has the line a rule bets, with its 95% range. Bright rules clear break-even with the whole range. Many rules were tried, so a few would do that by luck. The forward record decides.", null, forest(inMarket, (r) => openRule(r.id)),
        h("div", { class: "legend" }, h("span", {}, h("i", { class: "box", style: "background:var(--good)" }), "Made money"), h("span", {}, h("i", { class: "box", style: "background:var(--bad)" }), "Lost money"), h("span", {}, h("i", { class: "box hollow" }), "Short history, or only the seasons it was found on")));
      past.classList.add("plain", "second");
      return [past];
    }), h("section", { class: "card", id: "all-rules" },
      h("header", { class: "card-head" }, h("h3", { text: "Every rule, line by line" }), h("p", { class: "muted", text: "Open a rule for its exact test and its record season by season." })),
      h("details", { class: "fold-more rules-all", open: Boolean(focus) || state.open.has("rules"), ontoggle: (e) => state.open[e.currentTarget.open ? "add" : "delete"]("rules") }, h("summary", { text: `Show the ${rules.length} rule${rules.length === 1 ? "" : "s"}` }),
        h("div", { class: "filters" }, segmented([["all", "All rules"], ...["live", "candidate", "watch", "retired"].filter((s) => all.some((r) => r.status === s)).map((s) => [s, STATUS[s][0]])], state.status, (v) => { state.status = v; drawRest(); })),
        rules.length ? ruleTable(rules, S.picks || [], S.promote, S.veto_move, S.replay_projection) : empty("No rules match these filters."))),
      words("clv", "worth", "roi", "replay", "holdout", "forward", "veto", "opener", "interval", "unit", "edge", "bar"));
    rest.replaceChildren(...parts);
  };
  drawCharts();
  drawRest();
  if (focus) setTimeout(() => openRule(focus), 60); // after the router's scroll to the top
}
