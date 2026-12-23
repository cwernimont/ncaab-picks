// Team stat catalogue shared by the Matchup and Rubric views.
// dir: +1 higher is better, -1 lower is better, 0 = style (no good/bad).

export const STATS = {
  adjoe: { label: "Adjusted offense", short: "AdjO", dir: 1, d: 1, help: "Points scored per 100 possessions vs. an average defense." },
  adjde: { label: "Adjusted defense", short: "AdjD", dir: -1, d: 1, help: "Points allowed per 100 possessions vs. an average offense." },
  barthag: { label: "Power rating", short: "Barthag", dir: 1, d: 3, help: "Chance of beating an average team on a neutral floor." },
  adjt: { label: "Tempo", short: "Tempo", dir: 0, d: 1, help: "Possessions per regulation game." },
  efg_o: { label: "Effective FG%", dir: 1, d: 1, help: "Shooting, counting a three as 1.5 makes." },
  efg_d: { label: "Effective FG% allowed", dir: -1, d: 1 },
  to_o: { label: "Turnover rate", dir: -1, d: 1, help: "Share of possessions ending in a turnover." },
  to_d: { label: "Turnovers forced", dir: 1, d: 1 },
  orb_o: { label: "Offensive rebound rate", dir: 1, d: 1, help: "Share of own misses rebounded." },
  orb_d: { label: "Off. rebounds allowed", dir: -1, d: 1 },
  ftr_o: { label: "Free-throw rate", dir: 1, d: 1, help: "Free-throw attempts per field-goal attempt." },
  ftr_d: { label: "Free-throw rate allowed", dir: -1, d: 1 },
  tp_o: { label: "3-point %", dir: 1, d: 1 },
  tp_d: { label: "3-point % allowed", dir: -1, d: 1 },
  twp_o: { label: "2-point %", dir: 1, d: 1 },
  twp_d: { label: "2-point % allowed", dir: -1, d: 1 },
  ft_o: { label: "Free-throw %", dir: 1, d: 1 },
  tpr_o: { label: "3-point attempt rate", dir: 0, d: 1 },
  tpr_d: { label: "3-point rate allowed", dir: 0, d: 1 },
  ast_o: { label: "Assist rate", dir: 0, d: 1 },
  sos: { label: "Strength of schedule", dir: 1, d: 3 },
  wab: { label: "Wins above bubble", dir: 1, d: 1 },   // NCAAB only
  net: { label: "Net rating", dir: 1, d: 1, help: "Adjusted offense minus adjusted defense." },  // NBA
};

// Percentile (0 = worst in the league, 1 = best) for every team and stat.
export function percentiles(teams) {
  const names = Object.keys(teams);
  const out = Object.fromEntries(names.map((n) => [n, {}]));
  for (const [key, st] of Object.entries(STATS)) {
    const vals = names.filter((n) => typeof teams[n][key] === "number").map((n) => teams[n][key]);
    if (!vals.length) continue;
    const sorted = [...vals].sort((a, b) => a - b);
    const n = sorted.length;
    for (const name of names) {
      const v = teams[name][key];
      if (typeof v !== "number") continue;
      // fraction of teams strictly below, plus half the ties
      let lo = 0, hi = n;
      while (lo < hi) { const m = (lo + hi) >> 1; if (sorted[m] < v) lo = m + 1; else hi = m; }
      let eq = lo; while (eq < n && sorted[eq] === v) eq++;
      const p = n === 1 ? 0.5 : (lo + eq - 1) / (2 * (n - 1));
      out[name][key] = st.dir < 0 ? 1 - p : p;
    }
  }
  return out;
}

export function rankOf(pct, n) {
  return Math.max(1, Math.round((1 - pct) * (n - 1)) + 1);
}

export function letter(p) {
  if (p == null) return "—";
  if (p >= 0.93) return "A+";
  if (p >= 0.85) return "A";
  if (p >= 0.75) return "B+";
  if (p >= 0.62) return "B";
  if (p >= 0.5) return "C+";
  if (p >= 0.38) return "C";
  if (p >= 0.25) return "D";
  return "F";
}

// The efficiency model, quant/model/core.py `project`: the fallback when model.json has no
// team factors, and what snapshots made before the edge model froze.
export function project(home, away, lg, neutral, hca) {
  const poss = (home.adjt * away.adjt) / lg.tempo;
  const k = neutral ? 0 : hca;
  const hOff = home.adjoe * (1 + k), hDef = home.adjde * (1 - k);
  const aOff = away.adjoe * (1 - k), aDef = away.adjde * (1 + k);
  const homePts = ((hOff * aDef) / lg.eff) * (poss / 100);
  const awayPts = ((aOff * hDef) / lg.eff) * (poss / 100);
  return { homePts, awayPts, poss, margin: homePts - awayPts, total: homePts + awayPts };
}

export function league(teams) {
  const v = Object.values(teams);
  return {
    eff: v.reduce((a, t) => a + t.adjoe, 0) / v.length,
    tempo: v.reduce((a, t) => a + t.adjt, 0) / v.length,
  };
}

// The live projection, quant/model/edge.py `project` (PROJECTION = "edge"), from model.json:
// 3P% luck regressed out of AdjO/AdjD, four-factor gaps on the margin, and the totals model.
// `home`/`away` are teams.json profiles (team, conf, adjoe, adjde, adjt); `day` is the game's
// date; `minorPost` is the snapshot's `proj.minor_post` (an NIT/CBI/CIT-type game; false for a
// what-if matchup). Returns null when model.json carries no team factors. Keep in step with edge.py.
const FF = ["efg", "tov", "orb", "ftr"];

export function hasEdge(M) {
  if (M && M.sport === "nba") return Boolean(M.projection === "edge" && M.coef && M.coef.margin && M.coef.old_total);
  return Boolean(M && M.projection === "edge" && M.coef && M.teams && Object.keys(M.teams).length);
}

// The NBA desk's edge model (nba-picks quant/model/edge.py): the efficiency model plus rest, playoffs
// and the league's scoring (`recent_miss`: how far this season's totals have been missing lately).
// `oldTotal` is the total its paper rules were tested on. `rest` = {home, away}: days off before the game (0 = back-to-back; null = rested).
const REST_CAP = 3;
function nbaEdgeProject(home, away, lg, neutral, M, rest = {}, playoffs = false) {
  const p = project(home, away, lg, neutral, M.hca_eff);
  const cap = (r) => (r == null ? REST_CAP : Math.min(r, REST_CAP));
  const hb = rest.home === 0 ? 1 : 0, ab = rest.away === 0 ? 1 : 0;
  const margin = dot(M.coef.margin, [p.margin, ab - hb, cap(rest.home) - cap(rest.away)]);
  const league = (2 * lg.eff * lg.tempo) / 100, x = [hb + ab, playoffs ? 1 : 0];
  const total = league + (M.recent_miss || 0) + dot(M.coef.total, [1, p.total - league, ...x]);
  // The paper rules' total was tested on the ratings made with the weights of its day (`M.old`).
  const old = M.old && M.old.teams[home.team] && M.old.teams[away.team];
  const before = old ? project(M.old.teams[home.team], M.old.teams[away.team], M.old.league, neutral, M.hca_eff) : p;
  const oldTotal = dot(M.coef.old_total, [1, before.total, ...x]);
  return { homePts: (total + margin) / 2, awayPts: (total - margin) / 2, poss: p.poss, margin, total, oldTotal };
}

function leagueTeam(lgf) {
  return { g: 0, o: { ...lgf }, d: { ...lgf }, tpa_o_pp: 0, tpa_d_pp: 0 };
}

// Points per 100 possessions of 3P% luck in a team's [AdjO, AdjD].
function luck(f, lgf, M) {
  const [ad, ao] = M.coef.luck;
  const w = f.g / (f.g + M.prior_games);
  return [ao * (f.o.tp - lgf.tp) * f.tpa_o_pp * 300 * w, ad * (f.d.tp - lgf.tp) * f.tpa_d_pp * 300 * w];
}

const expected = (off, dfn, lgf, f) => off.o[f] + dfn.d[f] - lgf[f];

function pts(oh, dh, oa, da, poss, lg, k) {
  return [oh * (1 + k) * da * (1 + k) / lg.eff * poss / 100, oa * (1 - k) * dh * (1 - k) / lg.eff * poss / 100];
}

const dot = (b, x) => b.reduce((s, v, i) => s + v * x[i], 0);

// edge.is_late: March or April, when neutral-site totals run under the regular-season model.
const isLate = (day) => ["03", "04"].includes(String(day).slice(5, 7));

// For the NBA desk, `extra` is {rest, playoffs} (a what-if matchup: both rested, regular season).
// College: `oldMargin` and `oldTotal` are the same formula on the ratings its betting rules were tested on (`M.old`).
export function edgeProject(home, away, lg, neutral, M, day, minorPost = false, extra = {}) {
  if (!hasEdge(M)) return null;
  if (M.sport === "nba") return nbaEdgeProject(home, away, lg, neutral, M, extra.rest, extra.playoffs);
  const p = ncaabEdgeProject(home, away, lg, neutral, M, day, minorPost);
  const h0 = M.old && M.old.teams[home.team], a0 = M.old && M.old.teams[away.team];
  if (!h0 || !a0) return p;
  const old = ncaabEdgeProject({ ...home, ...h0 }, { ...away, ...a0 }, M.old.league, neutral, { ...M, prior_games: M.old.prior_games }, day, minorPost);
  return { ...p, oldMargin: old.margin, oldTotal: old.total };
}

function ncaabEdgeProject(home, away, lg, neutral, M, day, minorPost) {
  const lgf = M.league, c = M.coef, k = neutral ? 0 : M.hca_eff;
  const fh = M.teams[home.team] || leagueTeam(lgf), fa = M.teams[away.team] || leagueTeam(lgf);
  const [loH, ldH] = luck(fh, lgf, M), [loA, ldA] = luck(fa, lgf, M);
  const poss = (home.adjt * away.adjt) / lg.tempo;
  const [hp, ap] = pts(home.adjoe - loH, home.adjde - ldH, away.adjoe - loA, away.adjde - ldA, poss, lg, k);
  const mFeats = [hp - ap, ...FF.map((f) => 100 * (expected(fh, fa, lgf, f) - expected(fa, fh, lgf, f)))];
  const lh = Math.log(home.adjt / lg.tempo), la = Math.log(away.adjt / lg.tempo);
  const possHat = lg.tempo * Math.exp(dot(c.pace, [1, lh, la, lh * la, Math.abs(lh - la)]));
  const [php, pap] = pts(home.adjoe, home.adjde, away.adjoe, away.adjde, possHat, lg, k);
  const paceT = php + pap;
  const tpar = expected(fh, fa, lgf, "tpar") + expected(fa, fh, lgf, "tpar") - 2 * lgf.tpar;
  const tparGap = expected(fa, fh, lgf, "tpar") - expected(fh, fa, lgf, "tpar");
  const ftr = expected(fh, fa, lgf, "ftr") + expected(fa, fh, lgf, "ftr") - 2 * lgf.ftr;
  const ft = fh.o.ft + fa.o.ft - 2 * lgf.ft;
  // annotate.py treats a same-conference pairing as a conference game
  const conf = home.conf === away.conf ? c.conf[home.conf] ?? 0 : 0.25 * ((c.conf[home.conf] ?? 0) + (c.conf[away.conf] ?? 0));
  const seasonDay = Math.round((Date.parse(day) - Date.parse(M.season_start)) / 864e5);
  const tFeats = [1, paceT, hp + ap - paceT, 100 * tpar, 100 * tparGap, 100 * ftr, 100 * ft, conf,
    seasonDay < M.early_days ? 1 : 0, neutral && isLate(day) ? 1 : 0, minorPost ? 1 : 0];
  const margin = dot(c.margin, mFeats), total = dot(c.total, tFeats);
  return { homePts: (total + margin) / 2, awayPts: (total - margin) / 2, poss, margin, total };
}
