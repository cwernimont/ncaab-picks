// Paper trades: the Betting desk's shadow book (site/data/shadow.json). Rules bet on
// paper, graded against the real close, until one earns promotion to real money.
import { h, fmt, tile, tone, card, empty, segmented, shortDate, tipTime, resultBadge } from "../util.js";
import { sparkline } from "../charts.js";
import { viewHead } from "../app.js";
import { readinessPanel } from "./readiness.js";

const state = { market: "all", status: "all", watchOpen: true };
const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const STATUS = {
  live: ["Live", "Promoted: real picks follow this rule"],
  candidate: ["Candidate", "Held up so far; one step from promotion"],
  watch: ["Watch", "Tracked on paper; not yet evidence of an edge"],
};
const STATUS_ORDER = { live: 0, candidate: 1, watch: 2 };
// What each rule's evidence flag means; the chip shows the label, the tooltip the rest.
const EVIDENCE = {
  "walk-forward": ["Walk-forward", "Replayed on a model fit only on earlier seasons, so no season grades its own fit. The thresholds may have been chosen having seen the replay."],
  holdout: ["Holdout", "Tested on replay seasons after the one the rule was found on."],
  replay: ["Replay", "Backtested on past seasons at DraftKings' prices. Only the holdout seasons (after the one it was found on) are out of sample."],
  "forward-only": ["Forward only", "No clean backtest; judged on forward results only. Any replay number is from the season the rule was found on."],
};
const ENTRY = { open: "opener", first: "first line seen", pregame: "pregame line", close: "close" };
const ENTRY_HELP = {
  open: "The first line we saw, filed as the opener; it may have moved since DraftKings opened it.",
  first: "The first line we saw, whatever it has moved since the open. Our first look is usually hours after DraftKings opens.",
  pregame: "The latest line in the last minutes before tip.",
  close: "The closing line, so its CLV is zero by construction.",
};
const OPEN_ONLY_HELP = "Posts only while our first line still equals DraftKings' opener, so its record measures the true open. Games we first see after the line moved are skipped.";
const PROJECTION = { edge: "Edge projection", efficiency: "Efficiency model" };
const GRADED = new Set(["W", "L", "P"]);
const marketColor = (m) => css(m === "total" ? "--series-2" : "--series-1");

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
const statsText = (x) => x?.n ? `${record(x)} over ${x.n} bets · ${units(x.units)} · ROI ${pctSigned(x.roi)}` +
  (x.clv_mean == null ? "" : ` · CLV ${fmt.signed(x.clv_mean, 2)}` + (x.clv_lo == null ? "" : ` (${fmt.signed(x.clv_lo, 2)} to ${fmt.signed(x.clv_hi, 2)})`)) : null;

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
    r.entry === "close" ? "CLV not required (bets the close)" : `CLV ${b.clv ? "met" : `${L.clv_n ?? 0}/${P?.clv_n ?? "?"} bets, interval must clear 0`}`,
    `ROI ${b.roi ? "met" : `${L.n ?? 0}/${P?.roi_n ?? "?"} bets, must be above 0`}`,
  ];
  return parts.join(" · ") + (b.ready ? " · ready for a promotion PR" : "");
};

const toneOf = (x) => (x > 0 ? " tone-up" : x < 0 ? " tone-down" : "");

function ruleRow(r, span, picks, P, veto, proj) {
  const L = r.live || {}, K = r.live_kept || {}, R = r.replay || {}, HO = holdoutOf(r);
  const mine = picks.filter((p) => p.rule === r.id);
  const pending = mine.filter((p) => !GRADED.has(p.result) && p.result !== "void").length;
  const vetoedN = (L.n ?? 0) - (K.n ?? 0);
  const kv = (pairs) => h("dl", {}, pairs.filter(([, v]) => v).flatMap(([t, v]) => [h("dt", { text: t }), h("dd", { text: v })]));
  const k = (text) => h("span", { class: "k", text });
  const vetoMove = veto?.[r.market];
  const mkt = h("span", { class: "chip" + (r.market === "total" ? " total" : ""), text: r.market === "total" ? "Total" : "Spread" });
  return h("details", { class: "pt-row " + (r.status || ""), id: "rule-" + r.id },
    h("summary", {},
      // Phones show watch rules as this one line until tapped: name, market, holdout record and ROI.
      h("div", { class: "pt-mini", title: "Holdout record and ROI" },
        h("b", { text: r.name || r.id }), mkt.cloneNode(true),
        h("span", { class: "num", text: HO ? record(HO) : "—" }),
        h("span", { class: "num" + toneOf(HO?.roi), text: HO ? pctSigned(HO.roi) : "" })),
      h("div", { class: "pt-rule" },
        h("b", { text: r.name || r.id }),
        h("small", {}, mkt, ` at the ${ENTRY[r.entry] || r.entry}`,
          r.open_only ? h("span", { class: "oo-tag", title: OPEN_ONLY_HELP, text: "opener only" }) : null,
          evidenceChip(r.evidence))),
      h("div", { class: "pt-status" }, statusChip(r.status)),
      h("div", { class: "pt-n num" }, k("Forward"), record(L), pending ? h("small", { class: "muted", text: `+${pending} open` }) : null),
      h("div", { class: "pt-u num" + toneOf(L.n ? L.units : 0) }, k("Units"), units(L.n ? L.units : null)),
      h("div", { class: "pt-roi num" }, k("ROI"), pctSigned(L.n ? L.roi : null)),
      h("div", { class: "pt-kept num" }, k("Veto kept"), record(K),
        h("small", { class: "muted", text: L.n ? `${units(K.n ? K.units : 0)} · ${vetoedN} vetoed` : "" })),
      h("div", { class: "pt-clv" }, k("CLV (pts)"), clvCell(r, span)),
      h("div", { class: "pt-rep num" }, k("Holdout"), HO ? record(HO) : "—",
        h("small", { class: "muted", text: HO ? `${pctSigned(HO.roi)} · ${seasons(HO.seasons)}` : R.n ? "no holdout" : "" }))),
    h("div", { class: "ol-more" },
      kv([
        ["Status", (STATUS[r.status] || [r.status, ""]).join(": ")],
        ["Evidence", evidenceText(r.evidence)],
        ["Entry", r.open_only ? `Opener only. ${OPEN_ONLY_HELP}` : ENTRY_HELP[r.entry] || r.entry],
        ["Forward (paper)", statsText(L) || "No graded paper bets yet"],
        [`Forward, #5 veto applied`, L.n ? `${statsText(K) || "every bet vetoed"}${vetoMove == null ? "" : ` · skips bets the line already moved ${vetoMove}+ pts against`}` : null],
        ["Promotion bar", promoteText(r, P)],
        [`Replay holdout${HO ? " (" + seasons(HO.seasons) + ")" : ""}`, statsText(HO) || (R.n ? "None: the replay covers only the season the rule was found on" : null)],
        [`Replay, all seasons${R.seasons ? " (" + seasons(R.seasons) + ")" : ""}${R.base && PROJECTION[proj] ? ", " + PROJECTION[proj].toLowerCase() : ""}`, statsText(R)],
        ["Replay #5 veto split", R.veto ? `kept ${statsText(R.veto.kept) || "none"}; vetoed ${statsText(R.veto.vetoed) || "none"}` : null],
        ["Found on", r.explore ? seasons(r.explore) : null],
        ["Source", r.source],
        ["Rule id", r.id],
      ]),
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
  const head = h("div", { class: "pt-head", "aria-hidden": "true" },
    h("span", { class: "pt-rule", text: "Rule" }), h("span", { class: "pt-status", text: "Status" }),
    h("span", { class: "pt-n", text: "Forward" }), h("span", { class: "pt-u", text: "Units" }),
    h("span", { class: "pt-roi", text: "ROI" }), h("span", { class: "pt-kept", text: "Veto kept" }),
    h("span", { class: "pt-clv", text: "CLV pts · 95%" }),
    h("span", { class: "pt-rep", text: "Holdout" }));
  const row = (r) => ruleRow(r, span, picks, P, veto, proj);
  const watch = rules.filter((r) => r.status === "watch");
  if (!watch.length) return h("div", { class: "pt-list" }, head, rules.map(row));
  // Watch rules sit under a toggle. On desktop the toggle is hidden and the table runs
  // on; on phones it folds the list and each watch rule is a one-line row.
  const btn = h("button", { type: "button", class: "pt-watch-toggle", "aria-expanded": String(state.watchOpen) },
    h("span", { text: `Watch list (${watch.length})` }),
    h("small", { class: "muted", text: "holdout record · ROI" }));
  const group = h("div", { class: "pt-watch" + (state.watchOpen ? "" : " folded") }, btn, watch.map(row));
  btn.addEventListener("click", () => {
    state.watchOpen = !state.watchOpen;
    group.classList.toggle("folded", !state.watchOpen);
    btn.setAttribute("aria-expanded", String(state.watchOpen));
  });
  return h("div", { class: "pt-list" }, head, rules.filter((r) => r.status !== "watch").map(row), group);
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
  const ranked = rules.filter((r) => by.has(r.id))
    .sort((a, b) => (by.get(b.id).size - by.get(a.id).size) || ((b.live?.units ?? 0) - (a.live?.units ?? 0)))
    .slice(0, 6);
  if (!ranked.length) return empty("No graded paper picks yet. Each rule gets a running-units panel after its first result.");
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
        h("span", { class: "spark-key", style: `background:${marketColor(r.market)}` }),
        h("b", { title: r.name || r.id, text: r.name || r.id }),
        h("span", { class: "num" + (last > 0 ? " tone-up" : last < 0 ? " tone-down" : ""), text: fmt.units(last) })),
      el,
      h("small", { class: "muted", text: `${shortDate(new Date(points[0].x).toISOString().slice(0, 10))} to ${shortDate(new Date(points.at(-1).x).toISOString().slice(0, 10))}` })));
    draws.push(() => sparkline(el, {
      points, color: marketColor(r.market), domain, name: r.name || r.id,
      yFormat: (v) => fmt.units(v), xFormat: (v) => shortDate(new Date(v).toISOString().slice(0, 10)),
    }));
  }
  requestAnimationFrame(() => draws.forEach((d) => d()));
  return h("div", {},
    h("div", { class: "legend", style: "margin:0 0 10px" },
      h("span", {}, h("i", { style: `background:${css("--series-1")}` }), "Spread rule"),
      h("span", {}, h("i", { style: `background:${css("--series-2")}` }), "Total rule"),
      h("span", { text: "Same scale in every panel; the line is zero." })),
    grid);
}

function pickList(picks, rulesById, { showDate }) {
  return h("div", { class: "pt-picks" }, picks.map((p) => {
    const r = rulesById[p.rule];
    return h("div", { class: "pt-pick" },
      h("div", { class: "pt-pick-main" },
        h("b", {}, selection(p), h("small", { class: "muted", text: " " + fmt.price(p.price) })),
        h("small", { class: "muted", text: `${showDate ? shortDate(p.date) + " · " : ""}${p.matchup || `${p.away} at ${p.home}`}${p.posted_at ? " · posted " + tipTime(p.posted_at) : ""}` }),
        h("small", {},
          h("span", { class: "chip" + (p.market === "total" ? " total" : ""), text: p.market === "total" ? "Total" : "Spread" }),
          " ", r?.name || p.rule,
          p.vetoed ? h("span", { class: "veto-tag", title: "The #5 guard would skip this bet: the line already moved against it", text: ` · #5 veto${p.move == null ? "" : `, moved ${fmt.num(p.move, 1)}`}` }) : null)),
      h("div", { class: "pt-pick-num num" },
        h("span", { class: "k", text: "Close" }), lineText(p, p.close_line),
        h("small", { class: "muted", text: p.close_price == null ? "" : " " + fmt.price(p.close_price) })),
      h("div", { class: "pt-pick-num num" + (p.clv > 0 ? " tone-up" : p.clv < 0 ? " tone-down" : "") },
        h("span", { class: "k", text: "CLV" }), p.clv == null ? "—" : fmt.signed(p.clv, 1)),
      h("div", { class: "pt-pick-res" }, resultBadge(p.result || "pending"),
        h("span", { class: "num" + (p.profit > 0 ? " tone-up" : p.profit < 0 ? " tone-down" : ""), text: p.profit == null ? "" : fmt.units(p.profit) })));
  }));
}

export default function render(root, D, params = {}) {
  const S = D.shadow || { rules: [], picks: [] };
  // #paper?rule=<id> (from a pick's rule label or the readiness table): show every rule
  // and open that one.
  const focus = params.rule || null;
  if (focus) Object.assign(state, { market: "all", status: "all", watchOpen: true });
  const draw = () => {
    root.replaceChildren();
    viewHead(root, "Paper trades", "Every candidate rule bets on paper at real DraftKings prices and is graded against the close.");
    if (S.readiness || (S.rules || []).length) root.append(readinessPanel(S, D));
    root.append(h("p", { class: "note pt-timing" },
      h("strong", { text: "Timing matters. " }),
      "The model's edge lives at DraftKings' opener; our first look is usually after the line has moved (",
      h("a", { href: `https://github.com/cwernimont/${D.sport.repo}/issues${D.sport.id === "ncaab" ? "/28" : ""}`, target: "_blank", rel: "noopener", text: D.sport.id === "ncaab" ? "#28" : "issues" }),
      "). Rules marked “opener only” bet just the games we catch at the open; “first line seen” rules take whatever we see first."));
    const allRules = S.rules || [], allPicks = S.picks || [];
    if (!allRules.length && !allPicks.length) {
      root.append(empty("The shadow book hasn't published yet. Once the Betting desk's rules start paper trading, their records, closing-line value and picks show up here."));
      return;
    }
    const set = (k) => (v) => { state[k] = v; draw(); };
    root.append(h("div", { class: "filters" },
      segmented([["all", "All markets"], ["spread", "Spread"], ["total", "Total"]], state.market, set("market")),
      segmented([["all", "All rules"], ["live", "Live"], ["candidate", "Candidate"], ["watch", "Watch"]], state.status, set("status"))));
    const rules = allRules.filter((r) => (state.market === "all" || r.market === state.market) && (state.status === "all" || r.status === state.status))
      .sort((a, b) => (STATUS_ORDER[a.status] ?? 9) - (STATUS_ORDER[b.status] ?? 9) || (b.live?.units ?? 0) - (a.live?.units ?? 0) ||
        (holdoutOf(b)?.roi ?? -9) - (holdoutOf(a)?.roi ?? -9));
    const ids = new Set(rules.map((r) => r.id));
    const rulesById = Object.fromEntries(allRules.map((r) => [r.id, r]));
    const picks = allPicks.filter((p) => ids.has(p.rule) || (!rulesById[p.rule] && (state.market === "all" || p.market === state.market) && state.status === "all"));
    const graded = picks.filter((p) => GRADED.has(p.result));
    const won = graded.filter((p) => p.result === "W").length, lost = graded.filter((p) => p.result === "L").length;
    const pushed = graded.length - won - lost;
    const risked = graded.filter((p) => p.result !== "P").length;
    const profit = graded.reduce((a, p) => a + (p.profit || 0), 0);
    const clvs = picks.map((p) => p.clv).filter(Number.isFinite);
    const clv = clvs.length ? clvs.reduce((a, b) => a + b, 0) / clvs.length : null;
    const today = picks.filter((p) => p.date === D.meta.today)
      .sort((a, b) => (a.posted_at || "").localeCompare(b.posted_at || "") || (a.matchup || "").localeCompare(b.matchup || ""));

    root.append(h("div", { class: "tiles" },
      tile("Rules tracked", String(rules.length), ["live", "candidate", "watch"].map((s) => `${rules.filter((r) => r.status === s).length} ${s}`).join(" · ")),
      tile("Paper picks today", String(today.length), today.length ? `${today.filter((p) => p.close_line != null).length} tipped` : "none posted yet"),
      tile("Paper record", graded.length ? `${won}-${lost}${pushed ? "-" + pushed : ""}` : "—", won + lost ? fmt.pct(won / (won + lost)) + " wins · 52.4% breaks even" : "no graded paper bets yet"),
      tile("Paper units", graded.length ? fmt.units(profit) : "—", risked ? pctSigned(profit / risked) + " ROI, flat 1u stakes" : "", tone(graded.length ? profit : null)),
      tile("Avg closing-line value", clv == null ? "—" : fmt.signed(clv, 2) + " pts", "bet line vs closing line", tone(clv))));

    const P = S.promote;
    root.append(card("Rules", "Forward is the paper record since the rule went on the board; veto kept is the same record without the bets the #5 guard would skip; holdout is the replay on seasons after the one the rule was found on. CLV is forward once a rule has bets, the holdout (labeled) until then. The outlined chip says how the replay was tested (hover for what it means). Tap a rule for the full split.",
      P ? h("p", { class: "small muted", style: "margin:0 0 8px", text: `Promotion bar, forward paper bets only: CLV 95% interval above zero on ${P.clv_n}+ bets, and ROI above zero at real prices on ${P.roi_n}+ bets.` }) : null,
      rules.length ? ruleTable(rules, picks, P, S.veto_move, S.replay_projection) : empty("No rules match these filters.")));

    const recent = graded.sort((a, b) => b.date.localeCompare(a.date) || (b.posted_at || "").localeCompare(a.posted_at || "")).slice(0, 20);
    root.append(h("div", { class: "grid plots", style: "margin-top:16px" },
      card("Today's paper picks", "Posted lines at DraftKings. The close and CLV fill in once the game tips.",
        today.length ? pickList(today, rulesById, { showDate: false }) : empty("No paper picks today. Rules only fire when their spot comes up.")),
      card("Running units by rule", "Cumulative paper profit at 1 unit a bet, one point per day. The six rules with the longest records.", multiples(rules, picks)),
      card("Recently graded", recent.length ? `The last ${recent.length} results, newest first.` : null,
        recent.length ? pickList(recent, rulesById, { showDate: true }) : empty("Nothing graded yet. Results land the morning after each slate."))));
  };
  draw();
  const row = focus && document.getElementById("rule-" + focus);
  if (row) {
    row.open = true;
    row.classList.add("focus");
    // The router scrolls to the top after rendering; scroll to the rule after that.
    setTimeout(() => row.scrollIntoView({ block: "start" }), 0);
  }
}
