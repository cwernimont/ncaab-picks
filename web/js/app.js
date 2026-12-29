// Loads the exported JSON, then routes between tabs via the URL hash (#tab?key=value) so any
// view - e.g. a specific matchup - can be linked. `sport=` picks the desk (js/sports.js).
import { untable, h, $, clear, longDate } from "./util.js";
import { percentiles, league } from "./stats.js";
import { countUp, drop, hop, lens, reduced, reveal, swap, tilt } from "./motion.js";
import { follow } from "./score.js";
import { keepFresh } from "./fresh.js";
import { jump } from "./jump.js";
import { backdrop } from "./viz/backdrop.js";
import { alertNotice, alertSetup, onAlert } from "./alerts.js";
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
import sharp from "./views/sharp.js";
import callit from "./views/callit.js";

const VIEWS = [
  ["today", "Today", today],
  ["paper", "Paper trades", paper],
  ["matchup", "Matchup", matchup],
  ["teams", "Teams", teams],
  ["sharp", "Scoreboard", sharp],
  ["games", "Games", games],
  ["callit", "Call it", callit],
  ["performance", "Performance", performance],
  ["picks", "Pick history", picks],
  ["rubric", "Rubric", rubric],
  ["research", "Research", research],
];

// One page, every sport (js/sports.js): the toggle in the header swaps which desk's data the
// views render. Each sport's JSON is loaded once, on first use, and kept.
const cache = new Map();
let HOME = "ncaab";

// `onLost`: called when the file could not be read at all, so an empty page is never mistaken for an empty record.
async function load(base, name, fallback, onLost) {
  try {
    let r;
    for (const wait of [700, 0]) { // a phone between two signals usually answers the second time
      r = await fetch(`${base}${name}.json`, { cache: "no-cache" }).catch(() => null);
      if (r && r.status < 500) break;
      if (wait) await new Promise((done) => setTimeout(done, wait));
    }
    if (!r || r.status >= 500) throw new Error("unreachable");
    if (!r.ok) return fallback; // not published, which is an answer
    return await r.json();
  } catch {
    onLost?.();
    return fallback;
  }
}

export function parseHash() {
  const [tab, q] = location.hash.replace(/^#/, "").split("?");
  return { tab: tab || "today", params: Object.fromEntries(new URLSearchParams(q || "")) };
}

// The sport on screen: the link's `sport`, else the one this page was already showing, else the
// desk whose address this is, so a bookmark always opens what it says.
let showing = null;
function currentSport(params) {
  const want = params.sport || history.state?.sport || showing || HOME;
  return byId(want) ? want : HOME;
}

export function go(tab, params = {}) {
  const sport = currentSport(parseHash().params);
  const all = sport === HOME ? params : { sport, ...params };
  const q = new URLSearchParams(all).toString();
  location.hash = tab + (q ? "?" + q : "");
}

// Everything the views need for one sport: its JSON, team labels and league numbers.
async function loadSport(id, again = false) {
  const had = cache.get(id);
  if (had && !had.partial && !again) return had;
  const sport = byId(id), base = dataBase(sport, HOME);
  let lost = 0;
  const read = (name, fallback) => load(base, name, fallback, () => { lost++; });
  const metaRaw = await read("meta", null);
  if (!metaRaw) {
    const missing = { missing: true, offline: lost > 0, partial: lost > 0, sport };
    if (!(again && had)) cache.set(id, missing);
    return missing;
  }
  const [gamesTable, picksData, teamsData, researchData, outliersData, shadowData, modelData] = await Promise.all([
    read("games_table", null), read("picks", []), read("teams", { teams: {} }), read("research", null),
    read("outliers", null), read("shadow", { updated: null, rules: [], picks: [] }), read("model", null),
  ]);
  const gamesData = gamesTable ? untable(gamesTable) : lost ? [] : await read("games", []);
  // The paper book ships as a table, column names once. Older files, and the other desk's while it is
  // still to deploy, carry the plain list.
  const T = shadowData.pick_table;
  if (T) shadowData.picks = untable(T);
  const meta = { today: new Date().toISOString().slice(0, 10), params: {}, ...metaRaw };
  // Keep stable keys in the JSON and accept links made before ESPN labels.
  const names = { ...meta.display_names }, full = {};
  if (sport.short) for (const key of new Set([...Object.keys(teamsData.teams || {}), ...Object.keys(meta.looks || {})])) { // "Golden State Warriors" doesn't fit a phone
    const long = names[key] || key;
    full[names[key] = sport.short(long)] = long;
  }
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
  if (modelData?.old?.teams) modelData.old.teams = Object.fromEntries(Object.entries(modelData.old.teams).map(([key, f]) => [label(key), f]));
  let moves = null; // only the game pages need every line change, so it loads when one opens
  const D = {
    sport, names, label, fullName: (team) => full[team] || team, partial: lost > 0, moves: () => (moves ||= load(base, "moves", {})),
    meta, model: modelData, shadow: shadowData, games: gamesData, picks: picksData, teams, research: researchData, outliers: outliersData,
    pct: percentiles(teams), lg: Object.keys(teams).length ? league(teams) : null,
    teamNames: Object.keys(teams).sort(),
    looks: Object.fromEntries(Object.entries(meta.looks || {}).map(([key, v]) => [label(key), v])),
    go, home: id === HOME,
  };
  if (!(again && had && lost)) cache.set(id, D);
  return D;
}

function missingView(root, sport, offline, retry) {
  if (offline) return root.append(h("div", { class: "empty" }, h("h3", { text: "No connection" }), h("p", { text: "The numbers couldn't be loaded. Check your signal, then try again." }), h("button", { type: "button", class: "btn", onclick: retry, text: "Try again" })));
  const home = byId(HOME);
  root.append(h("div", { class: "empty" },
    h("h3", { text: `${sport.label} isn't published next to this page` }),
    h("p", { text: `The ${sport.name} desk publishes its own data (${sport.repo}). On the live site it loads here from ../${sport.repo}/data/. ` +
      `Served locally, only the ${home.label} desk's data is available: run that desk's export too, or open the live site.` })));
}

// Each history entry remembers how far down it was, so Back returns to the same place.
let settled = false, scrollTimer;
const remember = () => { if (settled) history.replaceState({ ...history.state, y: Math.round(scrollY) }, ""); };
function keepPlace() {
  history.scrollRestoration = "manual";
  window.addEventListener("scroll", () => { clearTimeout(scrollTimer); scrollTimer = setTimeout(remember, 140); }, { passive: true });
  document.addEventListener("click", () => { clearTimeout(scrollTimer); remember(); }, true);
}

// Slide a toggle's highlight under its active button.
function glide(wrap) {
  const on = [...wrap.children].find((el) => el.classList.contains("on") && el.offsetWidth), g = wrap.querySelector(".glide");
  if (!on || !g) return;
  const to = `translateX(${on.offsetLeft}px)`;
  // It stretches as it travels and settles, like a drop.
  if (g.style.transform && g.style.transform !== to && !reduced()) g.animate({ scale: ["1 1", "1.14 .84", ".97 1.05", "1 1"] }, { duration: 520, easing: "ease-out" });
  g.style.width = on.offsetWidth + "px";
  g.style.transform = to;
  if (wrap.scrollWidth > wrap.clientWidth) {
    wrap.scrollTo({ left: on.offsetLeft - (wrap.clientWidth - on.offsetWidth) / 2, behavior: reduced() ? "auto" : "smooth" });
  }
}

function themeToggle(redraw) {
  const root = document.documentElement;
  $("#theme").addEventListener("click", () => {
    const dark = getComputedStyle(root).colorScheme === "dark" ||
      (!root.dataset.theme && matchMedia("(prefers-color-scheme: dark)").matches);
    const next = dark ? "light" : "dark";
    swap(() => { root.dataset.theme = next; redraw(); });
    localStorage.setItem("quant.theme", next);
  });
}

async function main() {
  const homeMeta = await load("data/", "meta", null);
  HOME = homeSport(homeMeta);

  const tabs = $("#tabs"), toggle = $("#sports");
  tilt();
  lens($(".topbar-inner"));
  backdrop();
  // The team map is a canvas, so a new theme needs a redraw.
  themeToggle(() => render(true));
  matchMedia("(prefers-color-scheme: dark)").addEventListener("change", () => render(true));
  keepPlace();
  const logo = $("#brand .logo");
  $("#brand").addEventListener("pointerenter", (e) => { if (e.pointerType === "mouse") hop(logo, 9); });
  $("#brand").addEventListener("click", () => drop(logo, { height: 46, keep: 0.4, bounces: 4 }));
  tabs.append(h("span", { class: "glide", "aria-hidden": "true" }));
  toggle.append(h("span", { class: "glide", "aria-hidden": "true" }));
  // On a phone the first four tabs show and the rest sit under "More" (css/app.css).
  const menu = h("div", { class: "more-menu", id: "more-menu", hidden: true });
  const more = h("button", { type: "button", class: "more-tab", "aria-expanded": "false", "aria-controls": "more-menu", text: "More" });
  const openMenu = (on) => { menu.hidden = !on; more.setAttribute("aria-expanded", String(on)); };
  more.addEventListener("click", () => openMenu(menu.hidden));
  document.addEventListener("pointerdown", (e) => { if (!menu.hidden && !menu.contains(e.target) && e.target !== more) openMenu(false); }, true);
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !menu.hidden) { openMenu(false); more.focus(); } });
  VIEWS.forEach(([id, label], i) => {
    tabs.append(h("a", { href: "#" + id, "data-tab": id, class: i > 3 ? "extra" : "", text: label }));
    if (i > 3) menu.append(h("a", { href: "#" + id, "data-tab": id, text: label }));
  });
  tabs.append(more);
  tabs.after(menu);
  // Tapping the tab you are on goes back to the top, as phone apps do.
  tabs.addEventListener("click", (e) => { const a = e.target.closest("a.on"); if (a && a.hash === (location.hash || "#today")) { e.preventDefault(); window.scrollTo({ top: 0, behavior: reduced() ? "auto" : "smooth" }); } });
  const seek = () => { const D = cache.get(currentSport(parseHash().params)); if (D) jump(D, VIEWS); };
  menu.append(h("button", { type: "button", onclick: () => { openMenu(false); alertSetup(); }, text: "Phone alerts" }));
  menu.append(h("button", { type: "button", onclick: () => { openMenu(false); $("#theme").click(); }, text: "Light or dark" }));
  $("#find").addEventListener("click", seek);
  document.addEventListener("keydown", (e) => {
    if ((e.key === "k" && (e.metaKey || e.ctrlKey)) || (e.key === "/" && !e.metaKey && !e.ctrlKey && !e.target.closest?.("input, select, textarea, dialog"))) { e.preventDefault(); seek(); }
  });
  for (const s of SPORTS) {
    toggle.append(h("button", {
      type: "button", class: "sport", "data-sport": s.id, text: s.label, title: s.name,
      onclick: () => {
        showing = s.id;
        const { tab } = parseHash();
        const q = s.id === HOME ? "" : "?sport=" + s.id;
        location.hash = (tab || "today") + q;
      },
    }));
  }

  let seq = 0;
  // `still`: a redraw of the view already on screen (a resize), so no transition or scroll.
  const render = async (still = false) => {
    const mine = ++seq, back = still ? null : history.state?.y;
    if (!still) { settled = false; clearTimeout(scrollTimer); }
    openMenu(false);
    const { tab, params } = parseHash();
    if (tab === "paper" && params.rule) return location.replace("#sharp?" + new URLSearchParams(params)); // links made before the Scoreboard
    const id = currentSport(params);
    showing = id;
    history.replaceState({ ...history.state, sport: id }, "");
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
    const extra = VIEWS.indexOf(entry) > 3;
    more.setAttribute("aria-label", extra ? `More, on ${entry[1]}` : "More");
    more.classList.toggle("on", extra);
    for (const a of document.querySelectorAll("#tabs a, .more-menu a")) {
      a.classList.toggle("on", a.dataset.tab === entry[0]);
      a.href = "#" + a.dataset.tab + (id === HOME ? "" : "?sport=" + id);
      if (a.classList.contains("on")) a.setAttribute("aria-current", "page"); else a.removeAttribute("aria-current");
    }
    $("#brand").href = tabs.querySelector("a").href;
    glide(tabs);
    follow(D);
    fresh.taken();
    const draw = () => paint(D, sport, entry, params, still, back, VIEWS.some((v) => v[0] === tab) ? null : tab);
    if (still) draw(); else swap(draw);
  };

  function paint(D, sport, entry, params, still, back, lost) {
    const root = clear($("#view"));
    settled = true;
    if (D.missing) {
      $("#updated").textContent = D.offline ? "No connection" : "Not published here";
      missingView(root, sport, D.offline, () => render(true));
      return;
    }
    const gen = D.meta.generated ? new Date(D.meta.generated) : null;
    $("#updated").textContent = gen
      ? sport.label + " · updated " + gen.toLocaleString("en-US", { month: "short", day: "numeric", hour: "numeric", minute: "2-digit", timeZone: "America/New_York" }) + " ET"
      : "No data yet";
    for (const k of ["home", "away", "team"]) {
      if (params[k] && Object.hasOwn(D.names, params[k])) params[k] = D.label(params[k]);
    }
    if (D.partial) root.append(h("p", { class: "note", role: "status" }, "Some numbers didn't load, so parts of this page are empty. ", h("button", { type: "button", class: "btn", onclick: () => render(true), text: "Try again" })));
    if (lost) root.append(h("p", { class: "note", role: "status", text: `There's no page called "${lost}", so here is Today.` }));
    try {
      entry[2](root, D, params);
    } catch (e) {
      console.error(e);
      root.append(h("div", { class: "empty" }, h("p", { text: "Something went wrong rendering this view: " + e.message })));
    }
    if (entry[0] === "today" || entry[0] === "paper") alertNotice(D).then((note) => { if (note && cache.get(showing) === D && parseHash().tab === (location.hash ? entry[0] : "today") && !root.querySelector(".alert-gone")) { note.classList.add("alert-gone"); root.prepend(note); } }).catch(() => {});
    for (const el of root.querySelectorAll(".tile-value, .facts dd:not(.clock)")) countUp(el);
    root.querySelectorAll(".tiles .tile, .card, .pick").forEach((el, i) => {
      el.classList.add("rise");
      el.style.setProperty("--i", String(i % 5));
      if (back) el.classList.add("reveal", "in"); else reveal(el);
    });
    if (still) return;
    window.scrollTo({ top: back || 0, behavior: "instant" });
    // Charts size themselves a frame later; settle on the remembered spot once they have.
    if (back) requestAnimationFrame(() => requestAnimationFrame(() => { if (Math.abs(scrollY - back) < 1500) window.scrollTo({ top: back, behavior: "instant" }); }));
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
  // An app left open on a phone wakes with yesterday's numbers. After a minute away, redraw if the
  // desk has published since.
  let left = Date.now();
  document.addEventListener("visibilitychange", async () => {
    if (document.hidden) { left = Date.now(); return; }
    if (Date.now() - left < 60_000) return;
    renew();
  });
  const newer = async (id = showing) => {
    const fresh = await load(dataBase(byId(id), HOME), "meta", null);
    return Boolean(fresh && id === showing && fresh.generated !== cache.get(id)?.meta?.generated);
  };
  // Swap in what the desk has published since. The page keeps what it has until all of it has arrived.
  async function renew() {
    const id = showing, was = cache.get(id), at = (D) => (D?.meta?.generated ? new Date(D.meta.generated).toLocaleString("en-US", { hour: "numeric", minute: "2-digit", timeZone: "America/New_York" }) + " ET" : null);
    let lost = false;
    const meta = await load(dataBase(byId(id), HOME), "meta", null, () => { lost = true; });
    if (lost) return at(was) ? `No connection. Still ${at(was)}` : "No connection";
    if (!meta || (meta.generated === was?.meta?.generated && !was.partial)) { if (was) follow(was); return at(was) ? `Nothing new since ${at(was)}` : "Nothing new"; }
    const D = await loadSport(id, true);
    if (D.partial) return "Some of it didn't load. Try again";
    for (const other of [...cache.keys()]) if (other !== id) cache.delete(other);
    if (id === showing) render(true);
    return `Updated ${at(D)}`;
  }
  const fresh = keepFresh({ newer, renew });
  // An alert is about something new, so it opens on fresh data.
  onAlert((hash) => { cache.clear(); if (location.hash === hash) render(true); else location.hash = hash; });
  render();
}

export function viewHead(root, title, subtitle, ...right) {
  root.append(h("div", { class: "view-head" },
    h("div", {}, h("h2", { text: title }), subtitle ? h("p", { text: subtitle }) : null),
    right.length ? h("div", { class: "filters", style: "margin:0" }, ...right) : null));
}

export { longDate };
main();
