// Team stat catalogue shared by the Matchup and Rubric views.
// dir: +1 higher is better, -1 lower is better, 0 = style (no good/bad).

export const STATS = {
  adjoe: { label: "Adjusted offense", short: "AdjO", dir: 1, d: 1, help: "Points scored per 100 possessions vs. an average D1 defense." },
  adjde: { label: "Adjusted defense", short: "AdjD", dir: -1, d: 1, help: "Points allowed per 100 possessions vs. an average D1 offense." },
  barthag: { label: "Power rating", short: "Barthag", dir: 1, d: 3, help: "Chance of beating an average D1 team." },
  adjt: { label: "Tempo", short: "Tempo", dir: 0, d: 1, help: "Possessions per 40 minutes." },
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
  wab: { label: "Wins above bubble", dir: 1, d: 1 },
};

// Percentile (0 = worst in D1, 1 = best) for every team and stat.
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

// Same formula as quant/model.py so the browser can project any matchup.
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
