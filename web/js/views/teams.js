// Teams: the ratings behind every projection, as a map and a table.
import { h, fmt, card, empty, segmented, stage } from "../util.js";
import { STATS, rankOf } from "../stats.js";
import { teamMap } from "../viz/teammap.js";
import { crest } from "../crest.js";
import { fit, nearest } from "../jump.js";
import { hop, reduced } from "../motion.js";
import { sortableTable } from "./drill.js";
import { lately } from "../lately.js";
import { following, star } from "../following.js";

const state = { tilt: "flat", conf: {}, q: "" };
const FACTORS = ["efg_o", "to_o", "orb_o", "ftr_o", "efg_d", "to_d", "orb_d", "ftr_d"];

const mapCard = (el) => (el.classList.add("map-card"), el);

export default function render(root, D, params) {
  if (!D.teamNames.length) {
    root.append(stage("Teams", "Ratings appear here after the season's first games."));
    return;
  }
  const n = D.teamNames.length, byRank = [...D.teamNames].sort((a, b) => D.teams[a].rank - D.teams[b].rank);
  let team = D.teams[params.team] ? params.team : byRank.find((t) => following(D).has(t)) || byRank[0];
  const confs = [...new Set(D.teamNames.map((t) => D.teams[t].conf))].filter(Boolean).sort();
  const conf = confs.includes(state.conf[D.sport.id]) ? state.conf[D.sport.id] : null;
  const host = h("div", { class: "map" }), profile = h("div"), seg = h("span"), list = h("div", { class: "fit" });
  let map;
  const small = innerWidth < 700; // a phone gets the team first and the map under it

  const select = h("select", { class: "input", "aria-label": "Conference" }, h("option", { value: "", text: "All conferences" }), confs.map((c) => h("option", { value: c, text: c, selected: c === conf })));
  select.addEventListener("change", () => { state.conf[D.sport.id] = select.value || null; map?.conf(select.value || null); table(); });
  const search = h("input", { class: "input", type: "search", placeholder: "Find a team…", "aria-label": "Find a team", value: "" }), found = h("p", { class: "sub found", role: "status" });
  // The map and the table narrow as you type; Enter picks the best match.
  let hits = null;
  const choice = (t) => h("button", { type: "button", class: "btn", onclick: () => { search.value = ""; lookFor(); pick(t); } }, crest(D, t, 22), t);
  const lookFor = () => {
    const q = search.value.trim(), score = (t) => Math.max(fit(t, q, D.looks?.[t]?.[0]), fit(D.fullName(t), q));
    hits = q ? byRank.filter(score).sort((a, b) => score(b) - score(a)) : null;
    map?.find(hits && new Set(hits)); table();
    const near = q && !hits.length ? nearest(byRank, q) : [];
    found.replaceChildren(...(!q ? [] : hits.length ? [small ? `${hits.length} team${hits.length === 1 ? "" : "s"} ` : `${hits.length} team${hits.length === 1 ? "" : "s"}. Enter picks ${hits[0]}.`, ...(small ? hits.slice(0, 4).map(choice) : [])] : [`No team called "${q}". `, ...near.map(choice)]));
  };
  search.addEventListener("input", lookFor);
  search.addEventListener("keydown", (e) => { if (e.key === "Enter" && hits?.length) { const t = hits[0]; search.value = ""; lookFor(); pick(t); } });
  const view = () => {
    seg.replaceChildren(segmented([["flat", "Flat"], ["tilt", "3D with tempo"]], state.tilt, (v) => { state.tilt = v; view(); map.tilt(v === "tilt"); }));
    hint.textContent = state.tilt === "tilt" ? "Drag to turn it. Nearer teams play slower, farther teams faster." : "Top right is good at both ends. Select a team to see why.";
  };
  const hint = h("p", { class: "sub" });
  // The teams you follow, one tap away.
  const mine = h("div", { class: "leaps mine" }), drawMine = () => { const f = byRank.filter((t) => following(D).has(t)); mine.replaceChildren(...f.map((t) => h("button", { type: "button", onclick: () => pick(t) }, crest(D, t, 24), t))); mine.hidden = !f.length; };
  drawMine();
  const onFollow = () => (root.contains(mine) ? drawMine() : document.removeEventListener("follow", onFollow));
  document.addEventListener("follow", onFollow);
  const top = stage("Teams", `${n} teams, rated from every box score this season and adjusted for opponent and home court.`, null,
    h("div", { class: "filters", style: "margin:18px 0 6px" }, small ? null : [seg, select], search), found, mine, small ? null : [hint, host]);
  top.classList.add("plain");
  root.append(top);
  view();

  const bar = (k) => {
    const p = D.pct[team][k];
    return h("div", { title: STATS[k].help || null }, h("b", { text: fmt.num(D.teams[team][k], STATS[k].d) }), STATS[k].label,
      h("div", { class: "track" }, h("div", { class: "fill wide", style: `width:${Math.round((p ?? 0) * 100)}%` })), h("small", { class: "num", text: p == null ? "" : `#${rankOf(p, n)}` }));
  };
  const show = () => {
    const t = D.teams[team];
    const body = h("div", { class: "team-card reveal" },
      h("div", { class: "team-id" }, crest(D, team, 72), h("h3", {}, D.fullName(team), " ", star(D, team)), h("div", { class: "muted", text: `#${t.rank} · ${t.record} · ${t.conf}` })),
      h("div", { class: "bars" }, FACTORS.filter((k) => t[k] != null).map(bar)),
      h("div", {}, h("a", { class: "btn", href: "#rubric?" + new URLSearchParams({ team }), text: "Grade this team" })));
    profile.replaceChildren(card(null, null, body, lately(D, team)));
    requestAnimationFrame(() => requestAnimationFrame(() => body.classList.add("in")));
  };
  const pick = (name) => { team = name; map?.pick(name); show(); if (small) (profile.getBoundingClientRect().top < 0 ? top : null)?.scrollIntoView({ block: "start", behavior: reduced() ? "auto" : "smooth" }); hop(profile.querySelector(".crest"), 12); };

  const table = () => {
    const c = state.conf[D.sport.id], rows = D.teamNames.map((t) => D.teams[t]).filter((t) => (!c || t.conf === c) && (!hits || hits.includes(t.team)));
    const withBar = (k) => (t) => h("span", {}, fmt.num(t[k], STATS[k].d), h("span", { class: "cellbar", "aria-hidden": "true" }, h("i", { style: `width:${Math.round((D.pct[t.team][k] ?? 0) * 100)}%` })));
    list.replaceChildren(rows.length ? sortableTable([
      { key: "rank", label: "Rank", render: (t) => "#" + t.rank },
      { key: "team", label: "Team", render: (t) => h("span", { class: "with-crests" }, crest(D, t.team, 24), h("b", { text: t.team })) },
      { key: "record", label: "Record", right: true, sort: (t) => { const [w, l] = String(t.record).split("-").map(Number); return w / (w + l || 1); } },
      { key: "conf", label: "Conf", only: "desk" },
      { key: "adjoe", label: "Offense", right: true, render: withBar("adjoe") },
      { key: "adjde", label: "Defense", right: true, render: withBar("adjde") },
      { key: "adjt", label: "Tempo", only: "desk", right: true, render: (t) => fmt.num(t.adjt) },
      { key: "sos", label: "Schedule", only: "desk", right: true, render: (t) => fmt.num(t.sos, 3) },
    ], rows, { sortKey: "rank", sortDir: 1, rowKey: (t) => t.team, detail: (t) => h("div", { class: "drill" },
      [["Offense", FACTORS.slice(0, 4)], ["Defense", FACTORS.slice(4)]].map(([title, ks]) => h("div", {}, h("h4", { text: title }),
        h("div", { class: "kv" }, ks.flatMap((k) => [h("span", { text: STATS[k].label }), h("span", { text: `${fmt.num(t[k], 1)}  #${D.pct[t.team][k] == null ? "—" : rankOf(D.pct[t.team][k], n)}` })])))),
      h("div", {}, h("p", { class: "sub", text: `${t.conf} · tempo ${fmt.num(t.adjt)} · schedule ${fmt.num(t.sos, 3)}` }), h("a", { class: "btn", href: "#rubric?" + new URLSearchParams({ team: t.team }), text: "Grade this team" }), " ", h("button", { class: "btn", type: "button", onclick: () => pick(t.team), text: "Its games" }))) }) : empty("No teams match."));
  };
  show(); table();
  const onScores = () => { if (!root.contains(profile)) return document.removeEventListener("scores", onScores); const old = profile.querySelector(".lately"), now = lately(D, team); if (old && now) old.replaceWith(now); };
  document.addEventListener("scores", onScores);
  root.append(profile, h("div", { style: "height:16px" }), ...(small ? [mapCard(card("Offense and defense", null, h("div", { class: "filters", style: "margin:0 0 6px" }, seg, select), hint, host)), h("div", { style: "height:16px" })] : []), card("Every team", (innerWidth < 700 ? "Points per 100 possessions, for and against." : "Bars show the percentile, longer is better.") + " Open a row for the four factors.", list));
  requestAnimationFrame(() => {
    map = teamMap(host, D, { conf, picked: team, onPick: pick });
    if (state.tilt === "tilt") map.tilt(true);
  });
}
