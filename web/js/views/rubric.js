import { h, s, fmt, card, empty } from "../util.js";
import { STATS, letter, rankOf } from "../stats.js";
import { scatter } from "../charts.js";
import { viewHead } from "../app.js";

const KEY = "quant.rubric.v1";

// The evaluation template. Factor weights inside a category follow Dean Oliver's
// four-factor importance (shooting 40, turnovers 25, rebounding 20, free throws 15).
const PRESETS = {
  default: {
    label: "Four factors (default)",
    cats: [
      { id: "off", label: "Offense", weight: 50, help: "How efficiently the team scores.", factors: { efg_o: 40, to_o: 25, orb_o: 20, ftr_o: 15 } },
      { id: "def", label: "Defense", weight: 50, help: "How efficiently the team stops opponents.", factors: { efg_d: 40, to_d: 25, orb_d: 20, ftr_d: 15 } },
      { id: "shoot", label: "Shooting detail", weight: 0, help: "Where the shots come from and go in.", factors: { tp_o: 35, twp_o: 35, ft_o: 30, tp_d: 0, twp_d: 0 } },
      { id: "res", label: "Résumé", weight: 0, help: "Who they've played and what they've done with it.", factors: { sos: 50, wab: 50 } },
    ],
  },
};
PRESETS.defense = {
  label: "Defense first (55/45)",
  cats: PRESETS.default.cats.map((c) => ({ ...c, weight: c.id === "off" ? 45 : c.id === "def" ? 55 : c.weight })),
};
PRESETS.march = {
  label: "March résumé",
  cats: PRESETS.default.cats.map((c) => ({ ...c, weight: { off: 40, def: 45, shoot: 0, res: 15 }[c.id] })),
};

function clone(o) { return JSON.parse(JSON.stringify(o)); }
function loadRubric() {
  try { const r = JSON.parse(localStorage.getItem(KEY)); if (r && r.cats) return r; } catch {}
  return clone(PRESETS.default);
}
function saveRubric(r) { localStorage.setItem(KEY, JSON.stringify(r)); }

function downloadWeights(rubric) {
  const cats = rubric.cats.map(({ weight, factors }) => ({ weight, factors }));
  const json = JSON.stringify({ version: 1, cats }, null, 2);
  const url = URL.createObjectURL(new Blob([json], { type: "application/json" }));
  h("a", { href: url, download: "rubric.json" }).click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}

// Stats this desk's ratings publish (the NBA has no wins above bubble).
const has = (D, k) => D.teamNames.some((t) => D.teams[t][k] != null);

function catScore(pct, cat) {
  let tot = 0, wsum = 0;
  for (const [k, w] of Object.entries(cat.factors)) {
    if (!w || pct[k] == null) continue;
    tot += w * pct[k]; wsum += w;
  }
  return wsum ? tot / wsum : null;
}
function overall(pct, rubric) {
  let tot = 0, wsum = 0;
  for (const c of rubric.cats) {
    const sc = catScore(pct, c);
    if (!c.weight || sc == null) continue;
    tot += c.weight * sc; wsum += c.weight;
  }
  return wsum ? tot / wsum : null;
}

function ring(score) {
  const r = 46, c = 2 * Math.PI * r, v = score ?? 0;
  const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();
  return s("svg", { viewBox: "0 0 108 108", class: "grade-ring" },
    s("circle", { cx: 54, cy: 54, r, fill: "none", stroke: css("--grid"), "stroke-width": 9 }),
    s("circle", { cx: 54, cy: 54, r, fill: "none", stroke: css("--series-1"), "stroke-width": 9, "stroke-linecap": "round",
      "stroke-dasharray": `${c * v} ${c}`, transform: "rotate(-90 54 54)" }),
    s("text", { x: 54, y: 52, "text-anchor": "middle", "font-size": 26, "font-weight": 800, text: letter(score) }),
    s("text", { x: 54, y: 72, "text-anchor": "middle", "font-size": 12, fill: css("--ink-2"), text: score == null ? "" : Math.round(v * 100) + " / 100" }));
}

function slider(value, onInput, max = 100) {
  const inp = h("input", { type: "range", min: 0, max, step: 5, value });
  const out = h("output", { text: String(value) });
  inp.addEventListener("input", () => { out.textContent = inp.value; });
  inp.addEventListener("change", () => onInput(Number(inp.value))); // re-rank on release, not mid-drag
  return h("label", { class: "weight" }, h("span", { text: "weight" }), inp, out);
}

function pearson(xs, ys) {
  const n = xs.length, mx = xs.reduce((a, b) => a + b, 0) / n, my = ys.reduce((a, b) => a + b, 0) / n;
  let sxy = 0, sxx = 0, syy = 0;
  for (let i = 0; i < n; i++) { sxy += (xs[i] - mx) * (ys[i] - my); sxx += (xs[i] - mx) ** 2; syy += (ys[i] - my) ** 2; }
  return sxy / Math.sqrt(sxx * syy);
}

function walkthrough(P, sport) {
  const steps = [
    ["Start from opponent-adjusted ratings", h("span", {}, "Each morning we compute every team's ", h("code", { text: "AdjO" }), ", ", h("code", { text: "AdjD" }), " and ", h("code", { text: "tempo" }), " from the season's ESPN box scores, adjusted for opponent and home court. They already account for strength of schedule. The four factors below are the reasons a team has the AdjO/AdjD it has.")],
    ["Estimate possessions", h("span", {}, h("code", { text: "tempo A × tempo B ÷ league average tempo" }), ". Two fast teams play a fast game; one slow team drags it down.")],
    ["Project points", h("span", {}, h("code", { text: "offense × opponent defense ÷ league average × possessions ÷ 100" }), `. Home court nudges each side ${fmt.num((P.hca_eff ?? 0.014) * 100, 1)}%; neutral sites get nothing.`)],
    ["Turn that into a line and a total", "The margin becomes the model's fair spread, and the two scores add up to its fair total."],
    ["Respect the market", `Books see the same ratings, plus injury news. So we only trust ${Math.round((P.model_weight ?? 0.35) * 100)}% of any gap between our number and the line.`],
    ["Convert to a win probability", `${sport?.id === "ncaab" ? "College" : sport?.label || ""} results land about ${P.spread_sigma ?? 11} points either side of the spread (${P.total_sigma ?? 15} for totals), which turns the remaining gap into a probability.`],
    ["Bet only with a real edge", `Expected value at the posted price must be at least ${fmt.pct(P.min_ev ?? 0.03, 0)}. A raw gap above ${(P.max_raw_edge || {}).spread ?? 8} points (spread) is treated as missing information, not value, and skipped.`],
    ["Size the stake", `${P.kelly_fraction ?? 0.25}× Kelly on a 100-unit bankroll, rounded down to half units, capped at ${P.max_units ?? 3}u.`],
    ["Grade it, then learn", "The next morning every pick is graded and compared with the closing line. The Research tab tests whether these settings should change."],
  ];
  return h("div", { class: "steps" }, steps.map(([t, body], i) =>
    h("div", { class: "step-item" }, h("div", { class: "n", text: String(i + 1) }), h("div", {}, h("h4", { text: t }), h("p", {}, body)))));
}

export default function render(root, D, params) {
  viewHead(root, "Rubric", "How a team is evaluated and how a pick gets made, plus a sandbox to re-weight it.");
  if (!D.teamNames.length) return root.append(empty("Team ratings haven't been published yet."));

  root.append(h("div", { class: "grid g2" },
    card("How a pick gets made", "The live model, step by step, with its current settings.", walkthrough(D.meta.params || {}, D.sport)),
    card("The evaluation template", "What we grade every team on. Grades are league percentiles: A+ is top 7%, C+ is average.",
      h("div", { class: "note", style: "margin-bottom:12px" },
        "The live model works from AdjO/AdjD/tempo directly (step 3). This rubric breaks those down into the parts behind them so you can judge a team for yourself. Changing weights here is a sandbox: it re-ranks teams on this page but does not change the picks. If a weighting disagrees with the power rating in a way that keeps turning out right, that is a hypothesis for the Research tab."),
      h("div", { class: "template" }, PRESETS.default.cats.map((c) =>
        h("div", {}, h("b", { text: `${c.label} · default weight ${c.weight}` }),
          h("span", { text: Object.entries(c.factors).filter(([k]) => has(D, k)).map(([k, w]) => `${STATS[k].label} ${w}`).join(" · ") })))))));

  let rubric = loadRubric();
  let team = D.teams[params.team] ? params.team : D.teamNames.find((n) => D.teams[n].rank === 1) || D.teamNames[0];
  const host = h("div", { style: "margin-top:16px" });
  root.append(host);

  const draw = () => {
    const n = D.teamNames.length;
    const scores = Object.fromEntries(D.teamNames.map((t) => [t, overall(D.pct[t], rubric)]));
    const order = [...D.teamNames].sort((a, b) => (scores[b] ?? -1) - (scores[a] ?? -1));
    const rRank = Object.fromEntries(order.map((t, i) => [t, i + 1]));
    const T = D.teams[team], pct = D.pct[team];
    const sc = scores[team];

    const pick = h("input", { class: "input", list: "dl-rubric", value: team, placeholder: "Pick a team…" });
    pick.addEventListener("change", () => { if (D.teams[pick.value]) { team = pick.value; draw(); } });
    const presetSel = h("select", { class: "input", style: "min-width:200px" },
      h("option", { value: "", text: "Load a preset…" }),
      Object.entries(PRESETS).filter(([k]) => k !== "march" || D.sport.id === "ncaab").map(([k, v]) => h("option", { value: k, text: v.label })));
    presetSel.addEventListener("change", () => { if (PRESETS[presetSel.value]) { rubric = clone(PRESETS[presetSel.value]); saveRubric(rubric); draw(); } });

    const cats = rubric.cats.map((c, ci) => {
      const cs = catScore(pct, c);
      return h("div", { class: "cat" },
        h("div", { class: "cat-head" },
          h("h4", { text: c.label }), h("span", { class: "small muted", text: c.help }),
          h("span", { class: "score", text: cs == null ? "—" : `${letter(cs)} · ${Math.round(cs * 100)}` })),
        h("div", { style: "max-width:320px;margin-bottom:6px" }, slider(c.weight, (v) => { rubric.cats[ci].weight = v; saveRubric(rubric); redrawSoon(); })),
        Object.entries(c.factors).filter(([k]) => has(D, k)).map(([k, w]) => {
          const p = pct[k];
          return h("div", { class: "factor", title: STATS[k].help || "" },
            h("span", { text: STATS[k].label }),
            h("span", { class: "val", text: fmt.num(T[k], STATS[k].d) }),
            h("div", { class: "bar-cell" }, h("div", { class: "track" }, h("div", { class: "fill", style: `width:${Math.round((p ?? 0) * 100)}%` }))),
            h("span", { class: "grade", text: letter(p), title: p == null ? "" : `#${rankOf(p, n)} of ${n}` }),
            slider(w, (v) => { rubric.cats[ci].factors[k] = v; saveRubric(rubric); redrawSoon(); }));
        }));
    });

    const movers = D.teamNames
      .filter((t) => scores[t] != null)
      .map((t) => ({ t, diff: D.teams[t].rank - rRank[t] }))
      .sort((a, b) => Math.abs(b.diff) - Math.abs(a.diff)).slice(0, 10);

    const valid = D.teamNames.filter((t) => scores[t] != null);
    const r = valid.length > 2 ? pearson(valid.map((t) => scores[t]), valid.map((t) => D.teams[t].adjoe - D.teams[t].adjde)) : null;
    const scatterEl = h("div");

    host.replaceChildren(
      h("div", { class: "filters" }, pick, h("datalist", { id: "dl-rubric" }, D.teamNames.map((t) => h("option", { value: t }))),
        presetSel,
        h("button", { class: "btn", onclick: () => downloadWeights(rubric), text: "Export weights",
          title: "Download rubric.json for the offline ATS study in lab/studies/rubric.py" }),
        h("button", { class: "btn", onclick: () => { rubric = clone(PRESETS.default); saveRubric(rubric); draw(); }, text: "Reset weights" })),
      h("div", { class: "grid", style: "grid-template-columns:minmax(0,1fr)" },
        card(null, null,
          h("div", { class: "grade-hero" }, ring(sc),
            h("div", {},
              h("div", { style: "font-size:24px;font-weight:750;letter-spacing:-0.5px", text: team }),
              h("div", { class: "muted", text: `${T.record} · ${T.conf}` }),
              h("div", { style: "margin-top:6px" }, `Rubric rank `, h("b", { text: "#" + rRank[team] }), ` of ${n} · Power rank `, h("b", { text: "#" + T.rank })),
              h("div", { class: "small muted", text: rRank[team] < T.rank ? "Your weights like this team more than our ratings do." : rRank[team] > T.rank ? "Your weights like this team less than our ratings do." : "Your weights agree with our ratings exactly." }))),
          cats),
        h("div", { class: "grid", style: "align-content:start" },
          card("Rubric score vs efficiency margin", r == null ? null : `Every ${D.sport.league} team. Agreement with our AdjEM: r = ${r.toFixed(2)}. ${team} highlighted.`, scatterEl),
          card("Biggest disagreements with Power rank", "Where your weights and our ratings part ways most. Click to grade.",
            movers.map((m) => h("div", { class: "mover", onclick: () => { team = m.t; draw(); } },
              h("span", { text: m.t }),
              h("span", { class: "num " + (m.diff > 0 ? "tone-up" : "tone-down"), text: `#${rRank[m.t]} vs Rank #${D.teams[m.t].rank}` })))))));

    requestAnimationFrame(() => scatter(scatterEl, {
      height: 260, xLabel: "Efficiency margin (AdjO − AdjD)", yLabel: "Rubric score",
      format: (v) => fmt.num(v, 0),
      points: valid.map((t) => ({
        x: D.teams[t].adjoe - D.teams[t].adjde, y: scores[t] * 100, highlight: t === team,
        tipRows: [{ value: t }, { value: `Rubric #${rRank[t]}`, label: `Power rank #${D.teams[t].rank}` }],
        onClick: () => { team = t; draw(); },
      })),
    }));
  };
  let pending;
  const redrawSoon = () => { clearTimeout(pending); pending = setTimeout(draw, 250); };
  draw();
}
