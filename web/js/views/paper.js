// Paper trades: the Betting desk's shadow book (site/data/shadow.json). Rules bet on
// paper, graded against the real close, until one earns promotion to real money.
import { h, fmt, tile, tone, card, empty, segmented, shortDate, tipTime, resultBadge } from "../util.js";
import { sparkline } from "../charts.js";
import { viewHead } from "../app.js";

const state = { market: "all", status: "all" };
const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
const STATUS = {
  live: ["Live", "Promoted: real picks follow this rule"],
  candidate: ["Candidate", "Held up so far; one step from promotion"],
  watch: ["Watch", "Tracked on paper; not yet evidence of an edge"],
};
const STATUS_ORDER = { live: 0, candidate: 1, watch: 2 };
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

function statusChip(status) {
  const [label, help] = STATUS[status] || [status || "—", ""];
  return h("span", { class: "status-chip " + (status || ""), title: help, text: label });
}

// Mean CLV with its interval on an axis shared by every row; the dashed tick is zero.
function clvCell(live, span) {
  const m = live?.clv_mean, lo = live?.clv_lo, hi = live?.clv_hi;
  if (m == null) return h("span", { class: "muted", text: "—" });
  const at = (v) => `${(50 + (50 * Math.max(-span, Math.min(span, v))) / span).toFixed(1)}%`;
  const band = lo != null && hi != null;
  return h("div", { class: "clv-cell" },
    h("span", { class: "num" + (m > 0 ? " tone-up" : m < 0 ? " tone-down" : ""), text: fmt.signed(m, 2) }),
    h("div", { class: "ci", "aria-hidden": "true" },
      h("i", { class: "ci-zero" }),
      band ? h("i", { class: "ci-band", style: `left:${at(lo)};right:calc(100% - ${at(hi)})` }) : null,
      h("i", { class: "ci-dot", style: `left:${at(m)}` })),
    band ? h("small", { class: "muted num", text: `${fmt.signed(lo, 2)} to ${fmt.signed(hi, 2)}` }) : null);
}

function ruleRow(r, span, picks) {
  const L = r.live || {}, R = r.replay || {};
  const mine = picks.filter((p) => p.rule === r.id);
  const pending = mine.filter((p) => !GRADED.has(p.result) && p.result !== "void").length;
  const kv = (pairs) => h("dl", {}, pairs.filter(([, v]) => v).flatMap(([t, v]) => [h("dt", { text: t }), h("dd", { text: v })]));
  const k = (text) => h("span", { class: "k", text });
  return h("details", { class: "pt-row" },
    h("summary", {},
      h("div", { class: "pt-rule" },
        h("b", { text: r.name || r.id }),
        h("small", {},
          h("span", { class: "chip" + (r.market === "total" ? " total" : ""), text: r.market === "total" ? "Total" : "Spread" }),
          ` at the ${r.entry === "open" ? "opener" : r.entry === "close" ? "close" : "pregame line"}`)),
      h("div", { class: "pt-status" }, statusChip(r.status)),
      h("div", { class: "pt-n num" }, k("Live"), record(L), pending ? h("small", { class: "muted", text: ` +${pending} open` }) : null),
      h("div", { class: "pt-u num" + (L.units > 0 ? " tone-up" : L.units < 0 ? " tone-down" : "") }, k("Units"), units(L.n ? L.units : null)),
      h("div", { class: "pt-roi num" }, k("ROI"), pctSigned(L.n ? L.roi : null)),
      h("div", { class: "pt-clv" }, k("CLV (pts)"), clvCell(L, span)),
      h("div", { class: "pt-rep num" }, k("Replay"), record(R), h("small", { class: "muted", text: R.roi == null ? "" : " " + pctSigned(R.roi) }))),
    h("div", { class: "ol-more" },
      kv([
        ["Status", (STATUS[r.status] || [r.status, ""]).join(": ")],
        ["Live (paper)", L.n ? `${record(L)} over ${L.n} bets · ${units(L.units)} · ROI ${pctSigned(L.roi)}` : "No graded paper bets yet"],
        ["Closing-line value", L.clv_mean == null ? null : `${fmt.signed(L.clv_mean, 2)} pts per bet` + (L.clv_lo == null ? "" : `, 95% interval ${fmt.signed(L.clv_lo, 2)} to ${fmt.signed(L.clv_hi, 2)}`)],
        ["Replay", R.n ? `${record(R)} over ${R.n} bets${R.seasons ? ` (${Array.isArray(R.seasons) ? R.seasons.join(", ") : R.seasons})` : ""} · ${units(R.units)} · ROI ${pctSigned(R.roi)}${R.clv_mean == null ? "" : ` · CLV ${fmt.signed(R.clv_mean, 2)}`}` : null],
        ["Source", r.source],
        ["Rule id", r.id],
      ])));
}

function ruleTable(rules, picks) {
  const span = Math.max(1, ...rules.flatMap((r) => [r.live?.clv_lo, r.live?.clv_hi, r.live?.clv_mean]).filter(Number.isFinite).map(Math.abs));
  const head = h("div", { class: "pt-head", "aria-hidden": "true" },
    h("span", { class: "pt-rule", text: "Rule" }), h("span", { class: "pt-status", text: "Status" }),
    h("span", { class: "pt-n", text: "Live record" }), h("span", { class: "pt-u", text: "Units" }),
    h("span", { class: "pt-roi", text: "ROI" }), h("span", { class: "pt-clv", text: "CLV · 95%" }),
    h("span", { class: "pt-rep", text: "Replay" }));
  return h("div", { class: "pt-list" }, head, rules.map((r) => ruleRow(r, span, picks)));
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
          " ", r?.name || p.rule)),
      h("div", { class: "pt-pick-num num" },
        h("span", { class: "k", text: "Close" }), lineText(p, p.close_line),
        h("small", { class: "muted", text: p.close_price == null ? "" : " " + fmt.price(p.close_price) })),
      h("div", { class: "pt-pick-num num" + (p.clv > 0 ? " tone-up" : p.clv < 0 ? " tone-down" : "") },
        h("span", { class: "k", text: "CLV" }), p.clv == null ? "—" : fmt.signed(p.clv, 1)),
      h("div", { class: "pt-pick-res" }, resultBadge(p.result || "pending"),
        h("span", { class: "num" + (p.profit > 0 ? " tone-up" : p.profit < 0 ? " tone-down" : ""), text: p.profit == null ? "" : fmt.units(p.profit) })));
  }));
}

export default function render(root, D) {
  const S = D.shadow || { rules: [], picks: [] };
  const draw = () => {
    root.replaceChildren();
    viewHead(root, "Paper trades", "Every candidate rule bets on paper at real DraftKings prices and is graded against the close.");
    root.append(h("p", { class: "note pt-caveat" },
      h("strong", { text: "Paper trades: no money. " }), "Real picks stay paused until a rule is promoted."));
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
      .sort((a, b) => (STATUS_ORDER[a.status] ?? 9) - (STATUS_ORDER[b.status] ?? 9) || (b.live?.units ?? 0) - (a.live?.units ?? 0));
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

    root.append(card("Rules", "Live is the paper record since the rule went on the board; replay is the same rule run over past seasons. Tap a rule for its source and details.",
      rules.length ? ruleTable(rules, picks) : empty("No rules match these filters.")));

    const recent = graded.sort((a, b) => b.date.localeCompare(a.date) || (b.posted_at || "").localeCompare(a.posted_at || "")).slice(0, 20);
    root.append(h("div", { class: "grid plots", style: "margin-top:16px" },
      card("Today's paper picks", "Posted lines at DraftKings. The close and CLV fill in once the game tips.",
        today.length ? pickList(today, rulesById, { showDate: false }) : empty("No paper picks today. Rules only fire when their spot comes up.")),
      card("Running units by rule", "Cumulative paper profit at 1 unit a bet, one point per day. The six rules with the longest records.", multiples(rules, picks)),
      card("Recently graded", recent.length ? `The last ${recent.length} results, newest first.` : null,
        recent.length ? pickList(recent, rulesById, { showDate: true }) : empty("Nothing graded yet. Results land the morning after each slate."))));
  };
  draw();
}
