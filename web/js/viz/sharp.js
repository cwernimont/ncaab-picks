// The Scoreboard's drawings: what bets were worth against the closing line, as ranges, running totals,
// and a histogram. The verdict is worded here once, so no view can call the desk sharp by itself.
import { h, fmt, shortDate } from "../util.js";
import { barChart, hideTip, lineChart, showTip } from "../charts.js";
import { reveal } from "../motion.js";
import { distinct, gradeChip } from "../rules.js";

const pct = (x) => fmt.signed(x * 100, 1) + "%";
const GRADED = new Set(["W", "L", "P"]);

// The bets a closing line can judge, each once, oldest first: the same set as shadow.py `desk_sharp`.
export const earlyBets = (picks, market = "all") => distinct(picks.filter((p) => !p.late && GRADED.has(p.result) && p.entry !== "close"))
  .filter((p) => (market === "all" || p.market === market) && Number.isFinite(p.clv)).sort((a, b) => a.date.localeCompare(b.date) || (a.posted_at || "").localeCompare(b.posted_at || ""));

// In words, from the desk's own totals (shadow.json `sharp.all`).
export function verdict(x, min = 20) {
  if (!x || x.clv_n < min || x.worth_lo == null) return { answer: "Too early to say", tone: "even", why: `It takes at least ${min} graded bets with a closing number. We have ${x?.clv_n ?? 0}.` };
  const w = pct(x.worth), pts = `${fmt.num(Math.abs(x.clv_mean), 2)} points`;
  if (x.worth_lo > 0) return { answer: "Yes, so far", tone: "good", why: `Our numbers beat the closing line by ${pts} a bet, worth ${w} after the book's cut.` };
  if (x.worth > 0) return { answer: "Leaning that way", tone: "even", why: `Our numbers have been worth ${w} a bet after the book's cut, but luck could still explain it.` };
  if (x.clv_lo > 0) return { answer: "Not yet", tone: "bad", why: `Lines do move our way, by ${pts} a bet. The book's cut costs more than that, so each bet has been worth ${w}.` };
  return { answer: "Not yet", tone: "bad", why: `Lines don't clearly move our way (${fmt.signed(x.clv_mean, 2)} points a bet), so after the book's cut each bet has been worth ${w}.` };
}

// One row a line: name, dot with its 95% range, value. Zero is where a bet starts paying for the cut.
function rangeRows(rows, reach, wide = false) {
  const at = (v) => `${(50 + (50 * Math.max(-reach, Math.min(reach, v))) / reach).toFixed(2)}%`, step = reach > 0.11 ? 0.1 : 0.05, ticks = [];
  for (let v = -Math.floor(reach / step + 1e-9) * step; v <= reach; v += step) ticks.push(Math.round(v * 100) / 100);
  return h("div", { class: "forest" + (wide ? " wide-rows" : ""), style: `--z:${at(0)}` },
    h("div", { class: "fr-axis", "aria-hidden": "true" }, h("span"), h("div", {}, ticks.map((v) => h("i", { style: `left:${at(v)}`, text: v ? pct(v).replace(".0", "") : "pays the cut" }))), h("span")),
    rows.map(({ name, x, open, chip }, i) => {
      const band = x.worth_lo != null, text = `${name}: worth ${pct(x.worth)} a bet${band ? `, 95% range ${pct(x.worth_lo)} to ${pct(x.worth_hi)}` : ""}, ${x.clv_n} bets`;
      const tip = (e) => showTip(e, [{ value: name }, { value: pct(x.worth), label: "a bet, after the cut" }, ...(band ? [{ value: `${pct(x.worth_lo)} to ${pct(x.worth_hi)}`, label: "95% range" }] : []), ...(x.beat == null ? [] : [{ value: `${x.beat} beat, ${x.tied} tied, ${x.behind} lost`, label: "against the closing number" }]), { value: pct(x.roi ?? 0), label: `what they really returned, ${x.w}-${x.l}` }]);
      return h(open ? "button" : "div", { type: open ? "button" : null, class: `fr${x.worth_lo > 0 ? " clear" : ""}`, style: `--c:var(--${x.worth < 0 ? "bad" : "good"})`, "aria-label": open ? text : null, role: open ? null : "img", onclick: open ? () => { hideTip(); open(); } : null, onpointermove: tip, onpointerleave: hideTip },
        h("b", {}, name, chip || null),
        h("span", { class: "plot" }, h("i", { class: "zero" }), band ? h("i", { class: "band wide", style: `left:${at(x.worth_lo)};right:calc(100% - ${at(x.worth_hi)});--from:center;--i:${i}` }) : null, h("i", { class: "dot pop", style: `left:${at(x.worth)};--i:${i}` })),
        h("span", {}, pct(x.worth) + " ", h("small", { text: `${x.clv_n} bets` })));
    }));
}
const reachOf = (xs, floor) => Math.min(0.3, Math.max(floor, ...xs.flatMap((x) => [Math.abs(x.worth), Math.abs(x.worth_lo ?? 0), Math.abs(x.worth_hi ?? 0)]))) * 1.08;

export function ranges(groups, min) {
  const rows = groups.filter(([, x]) => x?.clv_n >= min && x.worth != null).map(([name, x]) => ({ name, x }));
  return rows.length ? h("div", { class: "desk-ranges" }, reveal(rangeRows(rows, reachOf(rows.map((r) => r.x), 0.06), true))) : null;
}

// Every rule that bets before the close, best first; the ones with too few bets wait under a line.
const ORDER = { sharp: 0, leaning: 1, short: 2, against: 3 };
export function ladder(rules, open) {
  const has = rules.filter((r) => r.live?.worth != null && r.bar?.sharp), low = (r) => r.live.worth_lo ?? -1;
  const graded = has.filter((r) => r.bar.sharp in ORDER).sort((a, b) => ORDER[a.bar.sharp] - ORDER[b.bar.sharp] || low(b) - low(a)), few = has.filter((r) => r.bar.sharp === "few").sort((a, b) => b.live.clv_n - a.live.clv_n);
  const row = (r) => ({ name: r.name || r.id, x: r.live, open: () => open(r), chip: ["few", "short"].includes(r.bar.sharp) ? null : gradeChip(r) }), reach = reachOf(graded.map((r) => r.live), 0.08);
  const paying = graded.filter((r) => r.live.worth > 0).length;
  const box = h("div", {}, graded.length ? h("p", { class: "ladder-say" }, h("b", { text: paying ? `${paying} of ${graded.length} pay for the cut so far` : `None of the ${graded.length} graded rules pays for the cut yet` })) : null, graded.length ? reveal(rangeRows(graded.map(row), reach)) : h("p", { class: "empty", text: "No rule has enough bets to be graded yet." }));
  if (few.length) box.append(h("details", { class: "fold-more" }, h("summary", { text: `${few.length} rule${few.length === 1 ? "" : "s"} with too few bets to grade` }), h("p", { class: "small muted", text: "Whatever these show, it could be luck." }), rangeRows(few.map(row), reach)));
  return box;
}

export function moneyChart(el, bets) {
  const days = new Map();
  let made = 0, due = 0;
  for (const p of bets) { made += p.profit || 0; due += p.worth || 0; days.set(p.date, [made, due]); }
  const at = (d) => new Date(d + "T12:00:00Z"), start = new Date(+at(bets[0].date) - 864e5);
  const line = (i) => [{ x: start, y: 0 }, ...[...days].map(([d, v]) => ({ x: at(d), y: v[i] }))];
  lineChart(el, { series: [{ name: "expected from the closing line", color: "var(--ink-3)", points: line(1) }, { name: "really made", color: "var(--series-1)", points: line(0) }], yFormat: (v) => fmt.units(v), xFormat: (v) => shortDate(new Date(+v).toISOString().slice(0, 10)) });
}

const sides = (bets) => [bets.filter((p) => p.clv > 0), bets.filter((p) => p.clv === 0), bets.filter((p) => p.clv < 0)];
// Beat, tied, lost: one bar, each part named under it.
export function splitBar(counts, brief = false) {
  const n = counts.reduce((a, b) => a + b, 0), parts = [["good", "Beat it"], ["even", "Tied"], ["bad", "Lost to it"]];
  return h("div", { class: "split", role: "img", "aria-label": `Against the closing number: beat it ${counts[0]} times, tied ${counts[1]}, lost to it ${counts[2]}` },
    h("div", { class: "split-bar" }, parts.map(([t], i) => (counts[i] ? h("i", { class: t, style: `flex:${counts[i]}` }) : null))),
    h("div", { class: "split-key" }, parts.map(([t, name], i) => h("span", {}, h("i", { class: t }), h("b", { text: counts[i] }), ` ${name.toLowerCase()}`, brief ? "" : ` (${fmt.pct(counts[i] / (n || 1), 0)})`))));
}

export function splitChart(el, bets) {
  const plot = h("div");
  el.append(splitBar(sides(bets).map((x) => x.length)), plot);
  const top = 3, bins = Array.from({ length: 2 * top + 1 }, (_, i) => ({ k: i - top, n: 0 })), bin = (v) => (v === 0 ? 0 : Math.sign(v) * Math.min(top, Math.ceil(Math.abs(v))));
  for (const p of bets) bins[bin(p.clv) + top].n++;
  const say = (k) => (k === 0 ? "the same number" : `${Math.abs(k) === top ? `more than ${top - 1}` : Math.abs(k) === 1 ? "up to 1" : `${Math.abs(k) - 1} to ${Math.abs(k)}`} point${Math.abs(k) === 1 ? "" : "s"} ${k > 0 ? "better" : "worse"}`);
  barChart(plot, { bars: bins.map(({ k, n }) => ({ label: k === 0 ? "same" : k === top ? "+2.5 up" : k === -top ? "−2.5 down" : (k > 0 ? "+" : "−") + Math.abs(k), value: n, color: `var(--${k > 0 ? "good" : k < 0 ? "bad" : "axis"})`, tipRows: [{ value: `${n} bet${n === 1 ? "" : "s"}` }, { value: say(k) }] })), yFormat: (v) => String(v) });
}

export function winsChart(el, bets) {
  const bars = sides(bets).map((g, i) => {
    const w = g.filter((p) => p.result === "W").length, n = g.filter((p) => p.result !== "P").length, q = n ? w / n : null, half = n ? 1.96 * Math.sqrt(0.25 / n) : 0;
    return { label: `${["Beat", "Tied", "Lost"][i]} ${n}`, value: q, color: "var(--series-1)", lo: n ? Math.max(0, q - half) : null, hi: n ? Math.min(1, q + half) : null, tipRows: [{ value: q == null ? "No bets yet" : fmt.pct(q), label: `${w}-${n - w}` }, ...(n && n < 100 ? [{ value: "Small sample" }] : [])] };
  });
  barChart(el, { bars, domain: [0, 1], ref: 110 / 210, yFormat: (v) => fmt.pct(v, 0) });
}
