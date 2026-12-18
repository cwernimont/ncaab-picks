import { comparison, gameRows } from "../comparison.js";
import { h, fmt, card, empty, normCdf, segmented } from "../util.js";
import { STATS, project, rankOf } from "../stats.js";
import { viewHead } from "../app.js";

const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();

// Each row compares like with like. "vs" rows put one team's offense against the other's defense.
const SECTIONS = [
  { title: "Overall", sub: "The inputs to the projection", rows: [["adjoe"], ["adjde"], ["barthag"], ["adjt"]] },
  { title: "Four factors · offense", sub: "How each team scores", rows: [["efg_o"], ["to_o"], ["orb_o"], ["ftr_o"]] },
  { title: "Four factors · defense", sub: "How each team stops people", rows: [["efg_d"], ["to_d"], ["orb_d"], ["ftr_d"]] },
  { title: "Shooting profile", rows: [["tp_o"], ["twp_o"], ["ft_o"], ["tpr_o"], ["tp_d"], ["twp_d"]] },
  { title: "Résumé", rows: [["sos"], ["wab"]] },
];

// Offense of one side vs the matching defensive stat of the other.
const CLASHES = [["efg_o", "efg_d", "Shooting"], ["to_o", "to_d", "Ball security vs pressure"], ["orb_o", "orb_d", "Offensive glass"], ["ftr_o", "ftr_d", "Getting to the line"]];

function halfbar(p, side, color) {
  return h("div", { class: "halfbar " + side }, h("i", { style: `width:${Math.round((p ?? 0) * 100)}%;background:${color}` }));
}

function row(D, a, b, key) {
  const st = STATS[key];
  const n = D.teamNames.length;
  const va = D.teams[a][key], vb = D.teams[b][key];
  if (va == null || vb == null) return null;
  const pa = D.pct[a][key], pb = D.pct[b][key];
  const winner = st.dir === 0 ? "" : pa > pb ? "win-l" : pb > pa ? "win-r" : "";
  const neutral = css("--ink-3");
  return h("div", { class: "fly-row " + winner, title: st.help || "" },
    h("div", { class: "v l", text: fmt.num(va, st.d) }),
    halfbar(pa, "l", st.dir === 0 ? neutral : css("--series-1")),
    h("div", { class: "lab" }, st.label, h("small", { text: st.dir === 0 ? "style, not graded" : `#${rankOf(pa, n)} vs #${rankOf(pb, n)} in D1` })),
    halfbar(pb, "r", st.dir === 0 ? neutral : css("--series-2")),
    h("div", { class: "v r", text: fmt.num(vb, st.d) }));
}

function clashRow(D, away, home, akey, hkey, label) {
  // Away team always on the left (blue), home on the right (orange), whoever has the ball.
  const n = D.teamNames.length;
  const pa = D.pct[away][akey], ph = D.pct[home][hkey];
  if (pa == null || ph == null) return null;
  const role = (k) => (k.endsWith("_o") ? "offense" : "defense");
  return h("div", { class: "fly-row " + (pa > ph ? "win-l" : pa < ph ? "win-r" : "") },
    h("div", { class: "v l", text: fmt.num(D.teams[away][akey], 1) }),
    halfbar(pa, "l", css("--series-1")),
    h("div", { class: "lab" }, label, h("small", { text: `#${rankOf(pa, n)} ${role(akey)} vs #${rankOf(ph, n)} ${role(hkey)}` })),
    halfbar(ph, "r", css("--series-2")),
    h("div", { class: "v r", text: fmt.num(D.teams[home][hkey], 1) }));
}

function teamSelect(D, value, onChange, id) {
  const inp = h("input", { class: "input", list: id, value, placeholder: "Type a team…", style: "min-width:220px" });
  const dl = h("datalist", { id }, D.teamNames.map((n) => h("option", { value: n })));
  inp.addEventListener("change", () => { if (D.teams[inp.value]) onChange(inp.value); });
  return h("span", {}, inp, dl);
}

export default function render(root, D, params) {
  if (!D.lg) {
    viewHead(root, "Matchup", "Compare any two teams.");
    return root.append(empty("Team ratings haven't been published yet."));
  }
  const names = D.teamNames;
  const todayGame = D.games.find((g) => g.date === D.meta.today);
  let away = D.teams[params.away] ? params.away : todayGame?.away || names[0];
  let home = D.teams[params.home] ? params.home : todayGame?.home || names[1];
  let neutral = params.neutral === "1";
  const update = () => D.go("matchup", { away, home, neutral: neutral ? 1 : 0 });

  viewHead(root, "Matchup", "Any two teams, side by side, with the model's projection worked out live.",
    teamSelect(D, away, (v) => { away = v; update(); }, "dl-away"),
    h("span", { class: "muted", text: "at" }),
    teamSelect(D, home, (v) => { home = v; update(); }, "dl-home"),
    segmented([["0", "Home court"], ["1", "Neutral"]], neutral ? "1" : "0", (v) => { neutral = v === "1"; update(); }),
    h("button", { class: "btn", onclick: () => { [away, home] = [home, away]; update(); }, text: "⇄ Swap" }));

  const A = D.teams[away], H = D.teams[home];
  const hca = D.meta.params.hca_eff ?? 0.014;
  const sigma = D.meta.params.spread_sigma ?? 11;
  const p = project(H, A, D.lg, neutral, hca);
  const winH = normCdf(p.margin / sigma);
  const fav = p.margin >= 0 ? home : away;
  const g = [...D.games, ...(D.meta.preview || [])].find((x) =>
    x.date >= D.meta.today && x.home === home && x.away === away && Boolean(x.neutral) === neutral &&
    (x.close || x.first));
  const mkt = g ? g.close || g.first : null;

  root.append(card(null, null,
    h("div", { class: "vs-head" },
      h("div", { class: "team-pick" },
        h("div", { class: "name", text: away }),
        h("div", { class: "sub", text: `#${A.rank} Power rank · ${A.record} · ${A.conf}` })),
      h("div", { class: "score-big" },
        h("div", { class: "pts" }, fmt.num(p.awayPts, 0), h("span", { text: "–" }), fmt.num(p.homePts, 0)),
        h("div", { class: "line", text: `${fav} by ${fmt.num(Math.abs(p.margin))} · total ${fmt.num(p.total)} · ${fmt.num(p.poss)} possessions` }),
        mkt ? h("div", { class: "line", text: `Market ${g.date} · ${home} ${fmt.line(mkt.home_spread)}, total ${mkt.total ?? "—"}` }) : null),
      h("div", { class: "team-pick right" },
        h("div", { class: "name", text: home }),
        h("div", { class: "sub", text: `#${H.rank} Power rank · ${H.record} · ${H.conf}${neutral ? "" : " · home"}` }))),
    g ? comparison(gameRows({ ...g, model: { home_line: -p.margin, total: p.total } }, mkt),
      "Live projection vs " + (g.close ? "close" : "first seen") + " · absolute errors in points") : null,
    h("div", { class: "wp" },
      h("i", { style: `flex:${1 - winH};background:${css("--series-1")}`, title: `${away} ${fmt.pct(1 - winH)}` }),
      h("i", { style: `flex:${winH};background:${css("--series-2")}`, title: `${home} ${fmt.pct(winH)}` })),
    h("div", { class: "legend", style: "justify-content:space-between" },
      h("span", {}, h("i", { class: "box", style: `background:${css("--series-1")}` }), `${away} ${fmt.pct(1 - winH, 0)} to win`),
      h("span", {}, `${home} ${fmt.pct(winH, 0)} to win`, h("i", { class: "box", style: `background:${css("--series-2")}` })))));

  const legend = h("p", { class: "small muted", style: "margin:0 0 8px" },
    "Bars show D1 percentile (longer = better). The stronger value in each row is darker.");

  const grid = h("div", { class: "grid g2", style: "margin-top:16px" });
  grid.append(card(`When ${away} has the ball`, `${away} offense vs ${home} defense`,
    h("div", { class: "fly" }, CLASHES.map(([o, d, l]) => clashRow(D, away, home, o, d, l)))));
  grid.append(card(`When ${home} has the ball`, `${away} defense vs ${home} offense`,
    h("div", { class: "fly" }, CLASHES.map(([o, d, l]) => clashRow(D, away, home, d, o, l)))));
  for (const sec of SECTIONS) {
    grid.append(card(sec.title, sec.sub, sec === SECTIONS[0] ? legend : null,
      h("div", { class: "fly" }, sec.rows.map(([k]) => row(D, away, home, k)))));
  }
  root.append(grid);
}
