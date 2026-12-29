import { h, s, fmt, card, empty, segmented } from "../util.js";
import { STATS, letter, rankOf } from "../stats.js";
import { scatter } from "../charts.js";
import { viewHead } from "../app.js";
import { crest } from "../crest.js";
import { fit, nearest } from "../jump.js";
import { flip, hop, reduced } from "../motion.js";

const KEY = "quant.rubric.v1";

// The evaluation template. Factor weights inside a category follow Dean Oliver's
// four-factor importance (shooting 40, turnovers 25, rebounding 20, free throws 15).
const PRESETS = {
  default: {
    label: "Four factors",
    cats: [
      { id: "off", label: "Offense", weight: 50, help: "How efficiently the team scores.", factors: { efg_o: 40, to_o: 25, orb_o: 20, ftr_o: 15 } },
      { id: "def", label: "Defense", weight: 50, help: "How efficiently the team stops opponents.", factors: { efg_d: 40, to_d: 25, orb_d: 20, ftr_d: 15 } },
      { id: "shoot", label: "Shooting detail", weight: 0, help: "Where the shots come from and go in.", factors: { tp_o: 35, twp_o: 35, ft_o: 30, tp_d: 0, twp_d: 0 } },
      { id: "res", label: "Résumé", weight: 0, help: "Who they've played and what they've done with it.", factors: { sos: 50, wab: 50 } },
    ],
  },
};
PRESETS.defense = {
  label: "Defense first",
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

// The grade as a ring that fills; `set` moves it, so a dragged slider is felt at once.
function ring() {
  const r = 46, c = 2 * Math.PI * r;
  const arc = s("circle", { class: "arc", cx: 54, cy: 54, r, fill: "none", stroke: "var(--series-1)", "stroke-width": 9, "stroke-linecap": "round", "stroke-dasharray": `0 ${c}`, transform: "rotate(-90 54 54)" });
  const mark = s("text", { x: 54, y: 58, "text-anchor": "middle", "font-size": 28, "font-weight": 800 }), pts = s("text", { x: 54, y: 76, "text-anchor": "middle", "font-size": 12, class: "of" });
  const el = s("svg", { viewBox: "0 0 108 108", class: "grade-ring", role: "img" }, s("circle", { cx: 54, cy: 54, r, fill: "none", stroke: "var(--grid)", "stroke-width": 9 }), arc, mark, pts);
  return { el, set(score) {
    const was = mark.textContent;
    arc.setAttribute("stroke-dasharray", `${c * (score ?? 0)} ${c}`);
    mark.textContent = letter(score);
    pts.textContent = score == null ? "" : `${Math.round(score * 100)} / 100`;
    el.setAttribute("aria-label", `Grade ${letter(score)}`);
    if (was && was !== mark.textContent) hop(mark, 5);
  } };
}

// Moves things while it's dragged (`live`), saves when it's let go (`done`).
function slider(name, value, live, done, max = 100) {
  const inp = h("input", { type: "range", min: 0, max, step: 5, value, "aria-label": `${name} weight` }), out = h("output", { text: String(value) });
  inp.addEventListener("input", () => { out.textContent = inp.value; live(Number(inp.value)); });
  inp.addEventListener("change", done);
  return h("label", { class: "weight" }, inp, out);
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

const phone = () => innerWidth < 700;
const state = { view: null };

export default function render(root, D, params) {
  viewHead(root, "Rubric", "What makes a team good? Drag the weights and watch the ladder argue back.");
  if (!D.teamNames.length) return root.append(empty("Team ratings haven't been published yet."));

  let rubric = loadRubric(), team = D.teams[params.team] ? params.team : D.teamNames.find((n) => D.teams[n].rank === 1) || D.teamNames[0];
  const N = D.teamNames.length, host = h("div");
  root.append(host);

  // ---- what the weights say, recomputed on every nudge
  let scores, order, place;
  const compute = () => {
    scores = Object.fromEntries(D.teamNames.map((t) => [t, overall(D.pct[t], rubric)]));
    order = [...D.teamNames].sort((a, b) => (scores[b] ?? -1) - (scores[a] ?? -1) || D.teams[a].rank - D.teams[b].rank);
    place = Object.fromEntries(order.map((t, i) => [t, i + 1]));
  };

  const build = () => {
    const AROUND = phone() ? 2 : 5; // teams above and below in the "around" view
    state.view ||= phone() ? "near" : "top";
    const face = ring(), who = h("div", { class: "grade-who" }), ladder = h("div", { class: "ladder" }), views = h("div"), lower = h("div"), catScores = [];
    const drawTeam = () => {
      const T = D.teams[team], up = T.rank - place[team];
      face.set(scores[team]);
      who.replaceChildren(h("div", { class: "grade-name" }, crest(D, team, 40), h("b", { text: team })), h("p", { class: "muted", text: `${T.record} · ${T.conf}` }),
        h("p", {}, scores[team] == null ? "Give something a weight to get a grade." : [h("b", { text: `#${place[team]}` }), ` of ${N} on your weights. Our ratings say #${T.rank}`, up ? `, so you like them ${Math.abs(up)} place${Math.abs(up) === 1 ? "" : "s"} ${up > 0 ? "more" : "less"}.` : ". You agree."]));
      rubric.cats.forEach((c, i) => { const v = catScore(D.pct[team], c); if (catScores[i]) catScores[i].textContent = v == null ? "—" : `${letter(v)} · ${Math.round(v * 100)}`; });
    };
    const rung = (t) => {
      const up = D.teams[t].rank - place[t];
      return h("button", { type: "button", class: "rung" + (t === team ? " on" : ""), "data-key": t, "aria-pressed": String(t === team), onclick: () => { team = t; build(); } },
        h("span", { class: "n", text: place[t] }), crest(D, t, 28), h("b", { text: t }),
        h("span", { class: "move " + (up > 0 ? "up" : up < 0 ? "down" : ""), "aria-label": up ? `${Math.abs(up)} places ${up > 0 ? "higher" : "lower"} than our ratings` : "same as our ratings", text: up > 0 ? `▲ ${up}` : up < 0 ? `▼ ${-up}` : "" }),
        h("span", { class: "g", text: letter(scores[t]) }));
    };
    const drawLadder = () => {
      const i = place[team] - 1, near = state.view === "near", from = near ? Math.max(0, Math.min(N - 2 * AROUND - 1, i - AROUND)) : 0, shown = order.slice(from, from + 2 * AROUND + 1);
      ladder.replaceChildren(...shown.map(rung), ...(near || shown.includes(team) ? [] : [h("i", { class: "gap", text: "⋯", "aria-hidden": "true" }), rung(team)]));
    };
    const drawViews = () => views.replaceChildren(segmented([["top", "Top of the ladder"], ["near", `Around ${team}`]], state.view, (v) => { state.view = v; drawViews(); flip(ladder, drawLadder); }));
    // While a slider moves: at most one shuffle every 90 ms, always finishing on the last value.
    let due = 0;
    const nudge = () => { if (due) return; due = setTimeout(() => { due = 0; compute(); drawTeam(); flip(ladder, drawLadder); }, 90); };
    const settle = () => { saveRubric(rubric); clearTimeout(pending); pending = setTimeout(() => { compute(); drawLower(); }, 200); };

    const pick = h("input", { class: "input", list: "dl-rubric", value: team, placeholder: "Pick a team…", "aria-label": "Team to grade" });
    pick.addEventListener("focus", () => pick.select());
    pick.addEventListener("change", () => {
      const how = (t) => Math.max(fit(t, pick.value, D.looks?.[t]?.[0]), fit(D.fullName(t), pick.value)), t = D.teams[pick.value] ? pick.value : [...D.teamNames].filter(how).sort((a, b) => how(b) - how(a) || D.teams[a].rank - D.teams[b].rank)[0] || nearest(D.teamNames, pick.value, 1)[0];
      if (t && t !== team) { team = t; build(); } else pick.value = team;
    });
    pick.addEventListener("focus", () => pick.select());
    const presets = Object.entries(PRESETS).filter(([key]) => key !== "march" || D.sport.id === "ncaab");
    const load = (cats) => { rubric = { cats: clone(cats) }; saveRubric(rubric); build(); };
    const shake = () => load(rubric.cats.map((c) => ({ ...c, weight: 5 * Math.floor(Math.random() * 21) })));

    const cats = rubric.cats.map((c, ci) => h("div", { class: "cat" },
      h("div", { class: "cat-head" }, h("h4", { text: c.label }), catScores[ci] = h("span", { class: "score" })),
      slider(c.label, c.weight, (v) => { rubric.cats[ci].weight = v; nudge(); }, settle),
      h("details", { class: "parts" }, h("summary", { text: "What's inside" }), h("p", { class: "small muted", text: c.help }),
        Object.entries(c.factors).filter(([key]) => has(D, key)).map(([key, w]) => {
          const v = D.pct[team][key];
          return h("div", { class: "factor", title: STATS[key].help || "" }, h("span", { text: STATS[key].label }), h("span", { class: "val", text: fmt.num(D.teams[team][key], STATS[key].d) }),
            h("div", { class: "bar-cell" }, h("div", { class: "track" }, h("div", { class: "fill wide", style: `width:${Math.round((v ?? 0) * 100)}%` }))),
            h("span", { class: "grade", text: letter(v), title: v == null ? "" : `#${rankOf(v, N)} of ${N}` }),
            slider(STATS[key].label, w, (x) => { rubric.cats[ci].factors[key] = x; nudge(); }, settle));
        }))));

    const scatterEl = h("div");
    const drawLower = () => {
      const valid = D.teamNames.filter((t) => scores[t] != null), net = (t) => D.teams[t].adjoe - D.teams[t].adjde;
      const r = valid.length > 2 ? pearson(valid.map((t) => scores[t]), valid.map(net)) : null;
      const movers = valid.map((t) => ({ t, diff: D.teams[t].rank - place[t] })).sort((a, b) => Math.abs(b.diff) - Math.abs(a.diff)).slice(0, 8);
      lower.replaceChildren(h("div", { class: "grid g2" },
        card("Your grade against our rating", r == null || Number.isNaN(r) ? "Every team, once something has a weight." : `Every ${D.sport.league} team. ${r > 0.9 ? "Your weights and our ratings mostly agree" : r > 0.6 ? "Your weights see some teams differently" : "Your weights see a different league"} (correlation ${r.toFixed(2)}).`, scatterEl),
        card("Where you disagree with us most", "Select a team to grade it.", movers.map((m) => h("button", { type: "button", class: "mover", onclick: () => { team = m.t; build(); scrollTo({ top: 0, behavior: reduced() ? "auto" : "smooth" }); } },
          h("span", { class: "with-crests" }, crest(D, m.t, 24), ` ${m.t}`), h("span", { class: "num", text: `you #${place[m.t]}, us #${D.teams[m.t].rank}` }))))));
      requestAnimationFrame(() => scatter(scatterEl, { height: 280, xLabel: "Points better than average, per 100 possessions", yLabel: "Your grade", format: (v) => fmt.num(v, 0),
        points: valid.map((t) => ({ x: net(t), y: scores[t] * 100, highlight: t === team, tipRows: [{ value: t }, { value: `You #${place[t]}`, label: `us #${D.teams[t].rank}` }], onClick: () => { team = t; build(); } })) }));
    };

    // On a phone the ladder sits above the sliders, short enough that both are in view.
    const rungs = h("div", { class: "rungs" }, views, ladder);
    host.replaceChildren(h("div", { class: "rubric-toy" },
      h("section", { class: "card" }, h("div", { class: "filters" }, pick, h("datalist", { id: "dl-rubric" }, D.teamNames.map((t) => h("option", { value: t })))),
        h("div", { class: "grade-hero" }, face.el, who),
        h("div", { class: "leaps presets", role: "group", "aria-label": "Ready-made weights" }, presets.map(([, v]) => h("button", { type: "button", onclick: () => load(v.cats), text: v.label })), h("button", { type: "button", onclick: shake, text: "Shake it up" })),
        phone() ? rungs : null, cats, h("p", { class: "small muted", text: "A sandbox: your weights are saved in this browser and never change a pick. " }, h("button", { type: "button", class: "term", onclick: () => downloadWeights(rubric), text: "Export weights" }))),
      phone() ? null : h("section", { class: "card" }, rungs)), lower);
    compute(); drawTeam(); drawViews(); drawLadder(); drawLower();
  };
  let pending;
  build();

  root.append(h("div", { class: "grid", style: "margin-top:16px" },
    h("details", { class: "card fold-card" }, h("summary", { text: "How a pick gets made, in nine steps" }), walkthrough(D.meta.params || {}, D.sport)),
    h("details", { class: "card fold-card" }, h("summary", { text: "What we grade every team on" }),
      h("p", { class: "note" }, "Grades are league percentiles: A+ is the top 7%, C+ is average. The live model starts from the opponent-adjusted ratings; this breaks those into the parts behind them."),
      h("div", { class: "template" }, PRESETS.default.cats.map((c) => h("div", {}, h("b", { text: `${c.label} · default weight ${c.weight}` }),
        h("span", { text: Object.entries(c.factors).filter(([key]) => has(D, key)).map(([key, w]) => `${STATS[key].label} ${w}`).join(" · ") })))))));
}
