// The rules against the vig: each rule's replay ROI over every season its line exists in, with
// its 95% interval, the candidates first. Hollow dots have little to say: too few seasons, or
// only the seasons the rule was found on.
import { h, fmt, roiError } from "../util.js";
import { showTip, hideTip } from "../charts.js";
import { reveal } from "../motion.js";
import { HISTORY, seasonsRun } from "../rules.js";

const pct = (x) => fmt.signed(x * 100, 1) + "%";
const lead = (r) => r.status === "candidate" || r.status === "live";
const REST = 6; // rules shown below the candidates before "Show all"
const all = { roi: false, worth: false };

// `worth`: the same drawing of what each opener rule's line moves are worth after the cut, bright
// when the whole range pays; hollow where the market's close isn't a fair enough yardstick (`fair`).
export function forest(rules, open, { kind = "roi", fair = [] } = {}) {
  const W = kind === "worth";
  const rows = W ? rules.filter((r) => r.entry === "open" && r.replay?.worth_lo != null).map((r) => ({ r, x: r.replay, v: r.replay.worth, fresh: fair.includes(r.market), lo: r.replay.worth_lo, hi: r.replay.worth_hi }))
    .sort((a, b) => lead(b.r) - lead(a.r) || b.v - a.v) : rules.map((r) => {
    const x = r.replay?.n ? r.replay : null, e = roiError(x);
    const fresh = Boolean(x?.holdout?.n) && r.bar?.history !== "short";
    return x && e != null ? { r, x, v: x.roi, fresh, lo: x.roi - e, hi: x.roi + e } : null;
  }).filter(Boolean).sort((a, b) => lead(b.r) - lead(a.r) || b.v - a.v);
  const wrap = h("div");
  if (!rows.length) return h("p", { class: "sub", text: "No rule here has a replay to show." });
  // Tiny samples would stretch the axis; clip it and let their bands run off the edge.
  const reach = Math.min(0.4, Math.max(W ? 0.05 : 0.12, ...rows.filter((q) => q.x.n >= 100).flatMap((q) => [Math.abs(q.lo), Math.abs(q.hi)]))) * 1.06;
  const at = (v) => `${(50 + (50 * Math.max(-reach, Math.min(reach, v))) / reach).toFixed(2)}%`;
  const few = rows.filter((q) => lead(q.r)).length + REST;
  const draw = () => {
    const shown = all[kind] ? rows : rows.slice(0, few);
    const step = reach > 0.25 ? 0.2 : reach > 0.1 ? 0.1 : 0.05, ticks = [];
    for (let v = -Math.floor(reach / step + 1e-9) * step; v <= reach; v += step) ticks.push(Math.round(v * 100) / 100);
    const list = h("div", { class: "forest", style: `--z:${at(0)}` },
      h("div", { class: "fr-axis", "aria-hidden": "true" }, h("span", { text: "Rule" }),
        h("div", {}, ticks.map((v) => h("i", { style: `left:${at(v)}`, text: v ? pct(v).replace(".0", "") : "break even" }))), h("span", { style: "text-align:right", text: W ? "worth, bets" : "ROI, bets" })),
      shown.map(({ r, x, v, fresh, lo, hi }, i) => {
        const clear = lo > 0;
        const tip = (e) => showTip(e, W ? [{ value: r.name || r.id }, { value: pct(v), label: `a bet, if the close is fair. 95% ${pct(lo)} to ${pct(hi)}` }, { value: `${fmt.signed(x.clv_mean, 2)} pts`, label: "average move our way" }, { value: pct(x.roi), label: `what it really returned over ${x.n} bets` },
          ...(fresh ? [] : [{ value: "Rough guide", label: "in this market the close hasn't matched results closely enough" }])] : [{ value: r.name || r.id }, { value: pct(x.roi), label: `replay ROI, 95% ${pct(lo)} to ${pct(hi)}` },
          { value: `${x.w}-${x.l}${x.p ? "-" + x.p : ""}`, label: `${fmt.pct(x.w / (x.w + x.l))} wins over ${seasonsRun(r)} season${seasonsRun(r) === 1 ? "" : "s"}` },
          ...(HISTORY[r.bar?.history] ? [{ value: HISTORY[r.bar.history][0] }] : []),
          x.holdout?.n ? { value: pct(x.holdout.roi), label: `after the seasons it was found on (${x.holdout.n} bets)` } : { value: "Found on these same seasons" },
          { value: r.live?.n ? `${r.live.w}-${r.live.l}` : "none yet", label: "forward paper bets" }]);
        return h("button", { type: "button", class: `fr ${r.status}${clear ? " clear" : ""}${fresh ? "" : " same"}`, style: `--c:var(--series-${r.market === "total" ? 2 : 1})`,
          "aria-label": `${r.name || r.id}: ${W ? "line move worth" : "replay ROI"} ${pct(v)}, 95% interval ${pct(lo)} to ${pct(hi)}, ${x.n} bets, ${r.status}`,
          onclick: () => { hideTip(); open(r); }, onpointermove: tip, onpointerleave: hideTip },
        h("b", {}, r.status === "watch" ? null : h("span", { class: "status-chip " + r.status, text: r.status }), r.name || r.id),
        h("span", { class: "plot" }, h("i", { class: "zero" }),
          h("i", { class: "band wide", style: `left:${at(lo)};right:calc(100% - ${at(hi)});--from:center;--i:${i}` }),
          h("i", { class: "dot pop", style: `left:${at(v)};--i:${i}` })),
        h("span", {}, pct(v) + " ", h("small", { text: `${x.n.toLocaleString("en-US")}` })));
      }));
    wrap.replaceChildren(reveal(list), ...(rows.length > few ? [h("button", { type: "button", class: "btn forest-more", onclick: () => { all[kind] = !all[kind]; draw(); }, text: all[kind] ? "Show fewer" : `Show all ${rows.length} rules` })] : []));
  };
  draw();
  return wrap;
}
