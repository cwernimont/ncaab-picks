// Loads the exported JSON, then routes between tabs via the URL hash (#tab?key=value) so any
// view - e.g. a specific matchup - can be linked. `sport=` picks the desk (js/sports.js).
import { h, $, clear, longDate } from "./util.js";
import { percentiles, league } from "./stats.js";
import { countUp, hop, reduced, reveal, swap, tilt } from "./motion.js";
import { SPORTS, byId, dataBase, homeSport } from "./sports.js";
import today from "./views/today.js";
import performance from "./views/performance.js";
import picks from "./views/picks.js";
import games from "./views/games.js";
import matchup from "./views/matchup.js";
import teams from "./views/teams.js";
import rubric from "./views/rubric.js";
import research from "./views/research.js";
import paper from "./views/paper.js";

const VIEWS = [
  ["today", "Today", today],
  ["paper", "Paper trades", paper],
  ["matchup", "Matchup", matchup],
  ["teams", "Teams", teams],
  ["games", "Games", games],
  ["performance", "Performance", performance],
  ["picks", "Pick history", picks],
  ["rubric", "Rubric", rubric],
  ["research", "Research", research],
];

// One page, every sport (js/sports.js): the toggle in the header swaps which desk's data the
// views render. Each sport's JSON is loaded once, on first use, and kept.
const cache = new Map();
let HOME = "ncaab";

async function load(base, name, fallback) {
  try {
    const r = await fetch(`${base}${name}.json`, { cache: "no-cache" });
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

// The sport on screen: the link's `sport`, else the last one picked here, else the home desk.
function currentSport(params) {
  const want = params.sport || localStorage.getItem("quant.sport") || HOME;
  return byId(want) ? want : HOME;
}

export function go(tab, params = {}) {
  const sport = currentSport(parseHash().params);
  const all = sport === HOME ? params : { sport, ...params };
  const q = new URLSearchParams(all).toString();
  location.hash = tab + (q ? "?" + q : "");
}

// Everything the views need for one sport: its JSON, team labels and league numbers.
async function loadSport(id) {
  if (cache.has(id)) return cache.get(id);
  const sport = byId(id), base = dataBase(sport, HOME);
  const metaRaw = await load(base, "meta", null);
  if (!metaRaw) {
    const missing = { missing: true, sport };
    cache.set(id, missing);
    return missing;
  }
  const [gamesData, picksData, teamsData, researchData, outliersData, shadowData, modelData] = await Promise.all([
    load(base, "games", []), load(base, "picks", []), load(base, "teams", { teams: {} }), load(base, "research", null),
    load(base, "outliers", null), load(base, "shadow", { updated: null, rules: [], picks: [] }), load(base, "model", null),
  ]);
  const meta = { today: new Date().toISOString().slice(0, 10), params: {}, ...metaRaw };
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
    sport, names, label,
    meta, model: modelData, shadow: shadowData, games: gamesData, picks: picksData, teams, research: researchData, outliers: outliersData,
    pct: percentiles(teams), lg: Object.keys(teams).length ? league(teams) : null,
    teamNames: Object.keys(teams).sort(),
    go,
  };
  cache.set(id, D);
  return D;
}

function missingView(root, sport) {
  const home = byId(HOME);
  root.append(h("div", { class: "empty" },
    h("h3", { text: `${sport.label} isn't published next to this page` }),
    h("p", { text: `The ${sport.name} desk publishes its own data (${sport.repo}). On the live site it loads here from ../${sport.repo}/data/. ` +
      `Served locally, only the ${home.label} desk's data is available: run that desk's export too, or open the live site.` })));
}

// Slide a toggle's highlight under its active button.
function glide(wrap) {
  const on = wrap.querySelector(".on"), g = wrap.querySelector(".glide");
  if (!on || !g) return;
  g.style.width = on.offsetWidth + "px";
  g.style.transform = `translateX(${on.offsetLeft}px)`;
  if (wrap.scrollWidth > wrap.clientWidth) {
    wrap.scrollTo({ left: on.offsetLeft - (wrap.clientWidth - on.offsetWidth) / 2, behavior: reduced() ? "auto" : "smooth" });
  }
}

function themeToggle() {
  const root = document.documentElement;
  $("#theme").addEventListener("click", () => {
    const dark = getComputedStyle(root).colorScheme === "dark" ||
      (!root.dataset.theme && matchMedia("(prefers-color-scheme: dark)").matches);
    const next = dark ? "light" : "dark";
    swap(() => { root.dataset.theme = next; });
    localStorage.setItem("quant.theme", next);
  });
}

async function main() {
  const homeMeta = await load("data/", "meta", null);
  HOME = homeSport(homeMeta);

  const tabs = $("#tabs"), toggle = $("#sports");
  tilt();
  themeToggle();
  $("#brand").addEventListener("pointerenter", () => hop($("#brand .logo"), 9));
  tabs.append(h("span", { class: "glide", "aria-hidden": "true" }));
  toggle.append(h("span", { class: "glide", "aria-hidden": "true" }));
  for (const [id, label] of VIEWS) tabs.append(h("a", { href: "#" + id, "data-tab": id, text: label }));
  for (const s of SPORTS) {
    toggle.append(h("button", {
      type: "button", class: "sport", "data-sport": s.id, text: s.label, title: s.name,
      onclick: () => {
        localStorage.setItem("quant.sport", s.id);
        const { tab } = parseHash();
        const q = s.id === HOME ? "" : "?sport=" + s.id;
        location.hash = (tab || "today") + q;
      },
    }));
  }

  let seq = 0;
  // `still`: a redraw of the view already on screen (a resize), so no transition or scroll.
  const render = async (still = false) => {
    const mine = ++seq;
    const { tab, params } = parseHash();
    const id = currentSport(params);
    localStorage.setItem("quant.sport", id);
    for (const b of toggle.querySelectorAll("button")) {
      b.classList.toggle("on", b.dataset.sport === id);
      b.setAttribute("aria-pressed", String(b.dataset.sport === id));
    }
    const sport = byId(id);
    document.documentElement.dataset.sport = id;
    glide(toggle);
    document.title = `The Quant · ${sport.label}`;
    const D = await loadSport(id);
    if (mine !== seq) return;  // a newer click won
    const entry = VIEWS.find((v) => v[0] === tab) || VIEWS[0];
    for (const a of tabs.querySelectorAll("a")) {
      a.classList.toggle("on", a.dataset.tab === entry[0]);
      a.href = "#" + a.dataset.tab + (id === HOME ? "" : "?sport=" + id);
      if (a.classList.contains("on")) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    }
    $("#brand").href = tabs.querySelector("a").href;
    glide(tabs);
    const draw = () => paint(D, sport, entry, params, still);
    if (still) draw(); else swap(draw);
  };

  function paint(D, sport, entry, params, still) {
    const root = clear($("#view"));
    if (D.missing) {
      $("#updated").textContent = "Not published here";
      missingView(root, sport);
      return;
    }
    const gen = D.meta.generated ? new Date(D.meta.generated) : null;
    $("#updated").textContent = gen
      ? sport.label + " · updated " + gen.toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZone: "America/New_York" }) + " ET"
      : "No data yet";
    for (const k of ["home", "away", "team"]) {
      if (params[k] && Object.hasOwn(D.names, params[k])) params[k] = D.label(params[k]);
    }
    try {
      entry[2](root, D, params);
    } catch (e) {
      console.error(e);
      root.append(h("div", { class: "empty" }, h("p", { text: "Something went wrong rendering this view: " + e.message })));
    }
    for (const el of root.querySelectorAll(".tile-value, .facts dd:not(.clock)")) countUp(el);
    root.querySelectorAll(".tiles .tile, .card, .pick").forEach((el, i) => {
      el.classList.add("rise");
      el.style.setProperty("--i", String(i % 5));
      reveal(el);
    });
    if (!still) window.scrollTo({ top: 0 });
  }
  window.addEventListener("hashchange", () => render());
  document.fonts?.ready.then(() => { glide(tabs); glide(toggle); });
  // Charts are drawn to the page width, so redraw when it changes. Height-only resizes
  // (a phone's URL bar collapsing on scroll) would otherwise reset filters and open rows.
  let resizeTimer, lastWidth = window.innerWidth;
  window.addEventListener("resize", () => {
    if (window.innerWidth === lastWidth) return;
    lastWidth = window.innerWidth;
    clearTimeout(resizeTimer);
    resizeTimer = setTimeout(() => render(true), 200);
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
