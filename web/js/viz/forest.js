// The rules against the vig: each rule's replay ROI with its 95% interval, the candidates first.
// Filled dots are seasons after the one the rule was found on; hollow ones have no such
// season, so the idea and its test share the same games.
import { h, fmt, roiError } from "../util.js";
import { showTip, hideTip } from "../charts.js";
import { reveal } from "../motion.js";

const pct = (x) => fmt.signed(x * 100, 1) + "%";
const lead = (r) => r.status === "candidate" || r.status === "live";
const REST = 6; // rules shown below the candidates before "Show all"
let all = false;

export function forest(rules, open) {
  const rows = rules.map((r) => {
    const fresh = Boolean(r.replay?.holdout?.n), x = fresh ? r.replay.holdout : lead(r) && r.replay?.n ? r.replay : null, e = roiError(x);
    return x && e != null ? { r, x, fresh, lo: x.roi - e, hi: x.roi + e } : null;
  }).filter(Boolean).sort((a, b) => lead(b.r) - lead(a.r) || b.x.roi - a.x.roi);
  const wrap = h("div");
  if (!rows.length) return h("p", { class: "sub", text: "No rule here has a replay to show." });
  // Tiny samples would stretch the axis; clip it and let their bands run off the edge.
  const reach = Math.min(0.4, Math.max(0.12, ...rows.filter((q) => q.x.n >= 100).flatMap((q) => [Math.abs(q.lo), Math.abs(q.hi)]))) * 1.06;
  const at = (v) => `${(50 + (50 * Math.max(-reach, Math.min(reach, v))) / reach).toFixed(2)}%`;
  const few = rows.filter((q) => lead(q.r)).length + REST;
  const draw = () => {
    const shown = all ? rows : rows.slice(0, few);
    const step = reach > 0.25 ? 0.2 : 0.1, ticks = [];
    for (let v = -Math.floor(reach / step + 1e-9) * step; v <= reach; v += step) ticks.push(Math.round(v * 100) / 100);
    const list = h("div", { class: "forest", style: `--z:${at(0)}` },
      h("div", { class: "fr-axis", "aria-hidden": "true" }, h("span", { text: "Rule" }),
        h("div", {}, ticks.map((v) => h("i", { style: `left:${at(v)}`, text: v ? pct(v).replace(".0", "") : "break even" }))), h("span", { style: "text-align:right", text: "ROI, bets" })),
      shown.map(({ r, x, fresh, lo, hi }, i) => {
        const clear = lo > 0;
        const tip = (e) => showTip(e, [{ value: r.name || r.id }, { value: pct(x.roi), label: `${fresh ? "holdout" : "replay"} ROI, 95% ${pct(lo)} to ${pct(hi)}` },
          { value: `${x.w}-${x.l}${x.p ? "-" + x.p : ""}`, label: `${fmt.pct(x.w / (x.w + x.l))} wins, ${[].concat(x.seasons || []).join(", ")}` },
          ...(fresh ? [] : [{ value: "Found on these same seasons" }]),
          { value: r.live?.n ? `${r.live.w}-${r.live.l}` : "none yet", label: "forward paper bets" }]);
        return h("button", { type: "button", class: `fr ${r.status}${clear ? " clear" : ""}${fresh ? "" : " same"}`, style: `--c:var(--series-${r.market === "total" ? 2 : 1})`,
          "aria-label": `${r.name || r.id}: replay ROI ${pct(x.roi)}, 95% interval ${pct(lo)} to ${pct(hi)}, ${x.n} bets, ${r.status}`,
          onclick: () => { hideTip(); open(r); }, onpointermove: tip, onpointerleave: hideTip },
        h("b", {}, r.name || r.id, r.status === "watch" ? null : h("span", { class: "status-chip " + r.status, text: r.status })),
        h("span", { class: "plot" }, h("i", { class: "zero" }),
          h("i", { class: "band wide", style: `left:${at(lo)};right:calc(100% - ${at(hi)});--from:center;--i:${i}` }),
          h("i", { class: "dot pop", style: `left:${at(x.roi)};--i:${i}` })),
        h("span", {}, pct(x.roi) + " ", h("small", { text: `${x.n.toLocaleString("en-US")}` })));
      }));
    wrap.replaceChildren(reveal(list), ...(rows.length > few ? [h("button", { type: "button", class: "btn forest-more", onclick: () => { all = !all; draw(); }, text: all ? "Show fewer" : `Show all ${rows.length} rules` })] : []));
  };
  draw();
  return wrap;
}
