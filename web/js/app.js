// Loads the exported JSON once, then routes between tabs via the URL hash
// (#tab?key=value) so any view - e.g. a specific matchup - can be linked.
import { h, $, clear, longDate } from "./util.js";
import { percentiles, league } from "./stats.js";
import today from "./views/today.js";
import performance from "./views/performance.js";
import picks from "./views/picks.js";
import games from "./views/games.js";
import matchup from "./views/matchup.js";
import rubric from "./views/rubric.js";
import research from "./views/research.js";
import paper from "./views/paper.js";

const VIEWS = [
  ["today", "Today", today],
  ["paper", "Paper trades", paper],
  ["performance", "Performance", performance],
  ["picks", "Pick history", picks],
  ["games", "Games", games],
  ["matchup", "Matchup", matchup],
  ["rubric", "Rubric", rubric],
  ["research", "Research", research],
];

async function load(name, fallback) {
  try {
    const r = await fetch(`data/${name}.json`, { cache: "no-cache" });
    if (!r.ok) throw new Error(r.status);
    return await r.json();
  } catch {
    return fallback;
  }
}

export function parseHash() {
  const [tab, q] = location.hash.replace(/^#/, "").split("?");
  return { tab: tab || "today", params: Object.fromEntries(new URLSearchParams(q || "")) };
}

export function go(tab, params = {}) {
  const q = new URLSearchParams(params).toString();
  location.hash = tab + (q ? "?" + q : "");
}

async function main() {
  const [meta, gamesData, picksData, teamsData, researchData, outliersData, shadowData, modelData] = await Promise.all([
    load("meta", { today: new Date().toISOString().slice(0, 10), params: {} }),
    load("games", []), load("picks", []), load("teams", { teams: {} }), load("research", null),
    load("outliers", null), load("shadow", { updated: null, rules: [], picks: [] }), load("model", null),
  ]);
  // Keep stable keys in the JSON and accept links made before ESPN labels.
  const names = meta.display_names || {};
  const label = (team) => names[team] || team;
  const teams = Object.fromEntries(Object.entries(teamsData.teams || {}).map(([key, team]) =>
    [label(key), { ...team, team: label(key) }]));
  for (const group of [gamesData, picksData, meta.preview || []]) {
    for (const row of group) {
      if (row.market === "spread" && row.selection) {
        const team = row[row.side];
        row.selection = label(team) + row.selection.slice(team.length);
      }
      row.home = label(row.home);
      row.away = label(row.away);
    }
  }
  // Paper picks carry a "Away at Home" label; split it so both names get ESPN labels.
  for (const p of shadowData.picks || []) {
    const m = !(p.away && p.home) && /^(.+?) (?:at|@|vs\.?) (.+)$/.exec(p.matchup || "");
    if (m) [p.away, p.home] = [m[1], m[2]];
    if (p.away && p.home) {
      if (p.market === "spread" && p.selection) {
        const team = p[p.side];
        if (team && p.selection.startsWith(team)) p.selection = label(team) + p.selection.slice(team.length);
      }
      p.away = label(p.away);
      p.home = label(p.home);
      p.matchup = `${p.away} at ${p.home}`;
    }
  }
  // Edge-model team factors are keyed like teams.json; give them the same labels.
  if (modelData && modelData.teams) {
    modelData.teams = Object.fromEntries(Object.entries(modelData.teams).map(([key, f]) => [label(key), f]));
  }
  const D = {
    meta, model: modelData, shadow: shadowData, games: gamesData, picks: picksData, teams, research: researchData, outliers: outliersData,
    pct: percentiles(teams), lg: Object.keys(teams).length ? league(teams) : null,
    teamNames: Object.keys(teams).sort(),
    go,
  };
  const gen = meta.generated ? new Date(meta.generated) : null;
  $("#updated").textContent = gen
    ? "Updated " + gen.toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZone: "America/New_York" }) + " ET"
    : "No data yet";

  const tabs = $("#tabs");
  for (const [id, label] of VIEWS) tabs.append(h("a", { href: "#" + id, "data-tab": id, text: label }));

  const render = () => {
    const { tab, params } = parseHash();
    for (const k of ["home", "away", "team"]) {
      if (params[k] && Object.hasOwn(names, params[k])) params[k] = label(params[k]);
    }
    const entry = VIEWS.find((v) => v[0] === tab) || VIEWS[0];
    for (const a of tabs.children) a.classList.toggle("on", a.dataset.tab === entry[0]);
    const root = clear($("#view"));
    try {
      entry[2](root, D, params);
    } catch (e) {
      console.error(e);
      root.append(h("div", { class: "empty" }, h("p", { text: "Something went wrong rendering this view: " + e.message })));
    }
    window.scrollTo({ top: 0 });
  };
  window.addEventListener("hashchange", render);
  // Charts are drawn to the page width, so redraw when it changes. Height-only resizes
  // (a phone's URL bar collapsing on scroll) would otherwise reset filters and open rows.
  let resizeTimer, lastWidth = window.innerWidth;
  window.addEventListener("resize", () => {
    if (window.innerWidth === lastWidth) return;
    lastWidth = window.innerWidth;
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(render, 200);
  });
  render();
}

export function viewHead(root, title, subtitle, ...right) {
  root.append(h("div", { class: "view-head" },
    h("div", {}, h("h2", { text: title }), subtitle ? h("p", { text: subtitle }) : null),
    right.length ? h("div", { class: "filters", style: "margin:0" }, ...right) : null));
}

export { longDate };
main();
