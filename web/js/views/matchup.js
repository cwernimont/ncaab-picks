import { comparison, gameRows } from "../comparison.js";
import { h, fmt, card, empty, normCdf, segmented, tipTime, shortDate, daysBetween } from "../util.js";
import { STATS, project, edgeProject, rankOf } from "../stats.js";
import { viewHead } from "../app.js";

const css = (n) => getComputedStyle(document.documentElement).getPropertyValue(n).trim();

// Each row compares like with like. "vs" rows put one team's offense against the other's defense.
const SECTIONS = [
  { title: "Overall", sub: "The inputs to the projection", rows: [["adjoe"], ["adjde"], ["barthag"], ["adjt"]] },
  { title: "Four factors · offense", sub: "How each team scores", rows: [["efg_o"], ["to_o"], ["orb_o"], ["ftr_o"]] },
  { title: "Four factors · defense", sub: "How each team stops people", rows: [["efg_d"], ["to_d"], ["orb_d"], ["ftr_d"]] },
  { title: "Shooting profile", rows: [["tp_o"], ["twp_o"], ["ft_o"], ["tpr_o"], ["tp_d"], ["twp_d"]] },
  { title: "Résumé", rows: [["sos"], ["wab"], ["net"]] },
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
    h("div", { class: "lab" }, st.label, h("small", { text: st.dir === 0 ? "style, not graded" : `#${rankOf(pa, n)} vs #${rankOf(pb, n)} in ${D.sport.league}` })),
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

const DONE = new Set(["STATUS_FINAL", "STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_CANCELLED", "STATUS_FORFEIT"]);
const LIVE = new Set(["STATUS_IN_PROGRESS", "STATUS_HALFTIME", "STATUS_END_PERIOD"]);

// Today's unfinished games plus tomorrow's preview, both teams rated, in tip order.
export function upcomingGames(D) {
  const seen = new Set(), out = [];
  for (const g of [...D.games, ...(D.meta.preview || [])]) {
    if (g.date < D.meta.today || g.result || DONE.has(g.status) || !g.tipoff) continue;
    if (!D.teams[g.home] || !D.teams[g.away]) continue;
    const key = g.id || `${g.date}:${g.away}@${g.home}`;
    if (seen.has(key)) continue;
    seen.add(key);
    out.push(g);
  }
  return out.sort((a, b) => a.tipoff.localeCompare(b.tipoff) || a.home.localeCompare(b.home));
}

const gameKey = (g) => g.id || `${g.date}:${g.away}@${g.home}`;

function dayLabel(day, today) {
  const diff = daysBetween(today, day);
  const name = diff === 0 ? "Today" : diff === 1 ? "Tomorrow" : null;
  return (name ? name + " · " : "") + shortDate(day);
}

// One option per game: "7:00 PM ET · Away @ Home −4.5". The spread sits next to the home team.
function gameOption(g) {
  const m = g.close || g.first;
  const spread = m && m.home_spread != null ? " " + fmt.line(m.home_spread) : "";
  const when = LIVE.has(g.status) ? "Live" : tipTime(g.tipoff);
  return `${when} · ${g.away} @ ${g.home}${spread}${g.neutral ? " (N)" : ""}`;
}

function gamePicker(D, games, value, onPick) {
  const sel = h("select", { class: "input game-picker", "aria-label": "Upcoming game" });
  const byDay = new Map();
  for (const g of games) {
    if (!byDay.has(g.date)) byDay.set(g.date, []);
    byDay.get(g.date).push(g);
  }
  for (const [day, gs] of byDay) {
    sel.append(h("optgroup", { label: `${dayLabel(day, D.meta.today)} · ${gs.length} games` },
      gs.map((g) => h("option", { value: gameKey(g), selected: gameKey(g) === value, text: gameOption(g) }))));
  }
  sel.append(h("option", { value: "custom", selected: value === "custom", text: "Custom matchup: any two teams…" }));
  sel.addEventListener("change", () => onPick(sel.value));
  return sel;
}

// The projection shown, and its label. Order: the slate's frozen `proj`, the live edge model
// from model.json, the efficiency model. `edgeP` is the edge projection for the paper rule.
function projection(D, H, A, neutral, hca, slate, day) {
  const live = edgeProject(H, A, D.lg, neutral, D.model, day, Boolean(slate?.proj?.minor_post),
    { rest: slate?.proj?.rest, playoffs: slate?.season_type === 3 });
  if (slate) {
    const q = slate.proj;
    const p = { homePts: q.home_pts, awayPts: q.away_pts, poss: q.poss, margin: q.margin, total: q.total };
    const edge = slate.proj_source === "edge";
    return {
      p, edgeP: edge ? p : live,
      source: edge ? "Model: edge projection · frozen this morning"
        : "Model: efficiency projection · frozen this morning, before the edge model went live",
    };
  }
  if (live) return { p: live, edgeP: live, source: "Model: edge projection · live from today's ratings" };
  return { p: project(H, A, D.lg, neutral, hca), edgeP: null, source: "Model: efficiency projection · edge team factors not published" };
}

// Edge model vs the first line we saw: the desk's opener rule. model.json `rule` carries its
// thresholds (NBA); without it, the NCAAB desk's (spread gap >= 3, total gap >= 4, |spread| <= 20).
// Information only, never a pick.
const NCAAB_RULE = { spread: 3, total: 4, maxSpread: 20, maxGap: null };

function paperRule(D, p, first, home, away, book) {
  const RULE = { ...NCAAB_RULE, ...(D.model?.rule || {}) };
  const tooBig = (gap, mkt) => RULE.maxGap && Math.abs(gap) > RULE.maxGap[mkt];
  if (!p || !first || (first.home_spread == null && first.total == null)) return null;
  const rows = [];
  if (first.home_spread != null) {
    const gap = p.margin + first.home_spread;  // > 0: the model likes the home side more than the book
    const side = gap >= 0 ? home : away;
    const line = gap >= 0 ? first.home_spread : -first.home_spread;
    const fires = Math.abs(gap) >= RULE.spread && Math.abs(first.home_spread) <= RULE.maxSpread && !tooBig(gap, "spread");
    const why = Math.abs(first.home_spread) > RULE.maxSpread ? `line past ${RULE.maxSpread}, rule skips`
      : tooBig(gap, "spread") ? `gap past ${RULE.maxGap.spread}, rule skips` : fires ? `gap ${RULE.spread}+: rule fires` : `below ${RULE.spread}`;
    rows.push(["Spread", `model ${home} ${fmt.line(+(-p.margin).toFixed(1))} vs ${fmt.line(first.home_spread)}`, `${side} ${fmt.line(line)} · gap ${fmt.num(Math.abs(gap))}`, why, fires]);
  }
  if (first.total != null) {
    const gap = p.total - first.total;
    const fires = Math.abs(gap) >= RULE.total && !tooBig(gap, "total");
    const why = tooBig(gap, "total") ? `gap past ${RULE.maxGap.total}, rule skips` : fires ? `gap ${RULE.total}+: rule fires` : `below ${RULE.total}`;
    rows.push(["Total", `model ${fmt.num(p.total)} vs ${first.total}`, `${gap >= 0 ? "Over" : "Under"} ${first.total} · gap ${fmt.num(Math.abs(gap))}`, why, fires]);
  }
  return h("div", { class: "paper-rule", role: "group", "aria-label": "Paper rule" },
    h("strong", {}, h("span", { class: "chip", text: "Paper rule" }),
      ` Edge model vs ${book || "DraftKings"} first seen · not a pick`),
    rows.map(([name, model, side, why, fires]) => h("div", { class: "paper-rule-row" + (fires ? " fires" : "") },
      h("b", { text: name }), h("span", { text: model }), h("span", { class: "side", text: side }),
      h("span", { class: "why", text: (fires ? "✓ " : "") + why }))));
}

export default function render(root, D, params) {
  if (!D.lg) {
    viewHead(root, "Matchup", "Compare any two teams.");
    return root.append(empty("Team ratings haven't been published yet."));
  }
  const names = D.teamNames;
  const upcoming = upcomingGames(D);
  // Default: the next game to tip; failing that the latest one already under way.
  const nextUp = upcoming.find((g) => Date.parse(g.tipoff) > Date.now() && !LIVE.has(g.status)) || upcoming.at(-1);
  let picked = params.game ? upcoming.find((g) => gameKey(g) === params.game) : null;
  if (!picked && params.away && params.home && params.custom !== "1") {
    picked = upcoming.find((g) => g.away === params.away && g.home === params.home) || null;
  }
  const custom = !picked && (params.custom === "1" || (params.away && params.home) || !nextUp);
  if (!picked && !custom) picked = nextUp;

  let away = picked ? picked.away : D.teams[params.away] ? params.away : names[0];
  let home = picked ? picked.home : D.teams[params.home] ? params.home : names[1];
  let neutral = picked ? Boolean(picked.neutral) : params.neutral === "1";
  const update = () => D.go("matchup", { custom: 1, away, home, neutral: neutral ? 1 : 0 });
  const pick = (key) => {
    if (key === "custom") return D.go("matchup", { custom: 1, away, home, neutral: neutral ? 1 : 0 });
    const g = upcoming.find((x) => gameKey(x) === key);
    if (g) D.go("matchup", { game: key, away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 });
  };

  const sub = upcoming.length
    ? "Pick an upcoming game, or any two teams, and see the model's projection worked out live."
    : "No upcoming games on the board. Compare any two teams.";
  viewHead(root, "Matchup", sub);
  root.append(h("div", { class: "filters matchup-filters" },
    upcoming.length ? gamePicker(D, upcoming, picked ? gameKey(picked) : "custom", pick) : null,
    custom
      ? h("div", { class: "custom-pair" },
        teamSelect(D, away, (v) => { away = v; update(); }, "dl-away"),
        h("span", { class: "muted", text: "at" }),
        teamSelect(D, home, (v) => { home = v; update(); }, "dl-home"),
        segmented([["0", "Home court"], ["1", "Neutral"]], neutral ? "1" : "0", (v) => { neutral = v === "1"; update(); }),
        h("button", { class: "btn", type: "button", onclick: () => { [away, home] = [home, away]; update(); }, text: "⇄ Swap" }))
      : h("button", { class: "btn link-btn", type: "button", onclick: () => pick("custom"), text: "Custom matchup" })));

  const A = D.teams[away], H = D.teams[home];
  const hca = D.meta.params.hca_eff ?? 0.014;
  const sigma = D.meta.params.spread_sigma ?? 11;
  const same = (x) => x.date >= D.meta.today && x.home === home && x.away === away && Boolean(x.neutral) === neutral;
  // A slate game's projection was frozen this morning; prefer it to a live re-projection.
  const slate = picked && picked.proj ? picked : D.games.find((x) => same(x) && x.proj) || null;
  const { p, source, edgeP } = projection(D, H, A, neutral, hca, slate, picked ? picked.date : D.meta.today);
  const winH = normCdf(p.margin / sigma);
  const fav = p.margin >= 0 ? home : away;
  const g = picked && (picked.close || picked.first) ? picked : [...D.games, ...(D.meta.preview || [])].find((x) =>
    same(x) && (x.close || x.first));
  const mkt = g ? g.close || g.first : null;

  root.append(card(null, null,
    h("div", { class: "vs-head" },
      h("div", { class: "team-pick" },
        h("div", { class: "name", text: away }),
        h("div", { class: "sub", text: `#${A.rank} Power rank · ${A.record} · ${A.conf}` })),
      h("div", { class: "score-big" },
        h("div", { class: "pts" }, fmt.num(p.awayPts, 0), h("span", { text: "–" }), fmt.num(p.homePts, 0)),
        h("div", { class: "line", text: `${fav} by ${fmt.num(Math.abs(p.margin))} · total ${fmt.num(p.total)} · ${fmt.num(p.poss)} possessions` }),
        h("div", { class: "line proj-source", text: source }),
        picked ? h("div", { class: "line", text: `${dayLabel(picked.date, D.meta.today)} · ${LIVE.has(picked.status) ? "live" : tipTime(picked.tipoff)}${picked.neutral ? " · neutral site" : ""}` }) : null,
        mkt ? h("div", { class: "line", text: `DraftKings ${g.close ? "" : "first seen "}· ${home} ${fmt.line(mkt.home_spread)}, total ${mkt.total ?? "—"}` })
          : picked ? h("div", { class: "line", text: "No market line posted yet" }) : null),
      h("div", { class: "team-pick right" },
        h("div", { class: "name", text: home }),
        h("div", { class: "sub", text: `#${H.rank} Power rank · ${H.record} · ${H.conf}${neutral ? "" : " · home"}` }))),
    g ? comparison(gameRows({ ...g, model: { home_line: -p.margin, total: p.total } }, mkt),
      "Projection vs " + (g.close ? "close" : "first seen") + " · absolute errors in points") : null,
    paperRule(D, edgeP, g && g.first, home, away, g && g.book),
    h("div", { class: "wp" },
      h("i", { style: `flex:${1 - winH};background:${css("--series-1")}`, title: `${away} ${fmt.pct(1 - winH)}` }),
      h("i", { style: `flex:${winH};background:${css("--series-2")}`, title: `${home} ${fmt.pct(winH)}` })),
    h("div", { class: "legend", style: "justify-content:space-between" },
      h("span", {}, h("i", { class: "box", style: `background:${css("--series-1")}` }), `${away} ${fmt.pct(1 - winH, 0)} to win`),
      h("span", {}, `${home} ${fmt.pct(winH, 0)} to win`, h("i", { class: "box", style: `background:${css("--series-2")}` })))));

  const legend = h("p", { class: "small muted", style: "margin:0 0 8px" },
    `Bars show ${D.sport.league} percentile (longer = better). The stronger value in each row is darker.`);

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
