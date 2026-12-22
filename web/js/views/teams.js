// Teams: the ratings behind every projection, as a map and a table.
import { h, fmt, card, empty, segmented, stage } from "../util.js";
import { STATS, rankOf } from "../stats.js";
import { teamMap } from "../viz/teammap.js";
import { sortableTable } from "./drill.js";

const state = { tilt: "flat", conf: {}, q: "" };
const FACTORS = ["efg_o", "to_o", "orb_o", "ftr_o", "efg_d", "to_d", "orb_d", "ftr_d"];

export default function render(root, D, params) {
  if (!D.teamNames.length) {
    root.append(stage("Teams", "Ratings appear here after the season's first games."));
    return;
  }
  const n = D.teamNames.length, byRank = [...D.teamNames].sort((a, b) => D.teams[a].rank - D.teams[b].rank);
  let team = D.teams[params.team] ? params.team : byRank[0];
  const confs = [...new Set(D.teamNames.map((t) => D.teams[t].conf))].filter(Boolean).sort();
  const conf = confs.includes(state.conf[D.sport.id]) ? state.conf[D.sport.id] : null;
  const host = h("div", { class: "map" }), profile = h("div"), seg = h("span"), list = h("div");
  let map;

  const select = h("select", { class: "input", "aria-label": "Conference" }, h("option", { value: "", text: "All conferences" }), confs.map((c) => h("option", { value: c, text: c, selected: c === conf })));
  select.addEventListener("change", () => { state.conf[D.sport.id] = select.value || null; map?.conf(select.value || null); table(); });
  const search = h("input", { class: "input", list: "dl-teams", placeholder: "Find a team…", "aria-label": "Find a team" });
  search.addEventListener("change", () => { if (D.teams[search.value]) { pick(search.value); search.value = ""; } });
  const view = () => {
    seg.replaceChildren(segmented([["flat", "Flat"], ["tilt", "3D with tempo"]], state.tilt, (v) => { state.tilt = v; view(); map.tilt(v === "tilt"); }));
    hint.textContent = state.tilt === "tilt" ? "Drag to turn it. Nearer teams play slower, farther teams faster." : "Top right is good at both ends. Select a team to see why.";
  };
  const hint = h("p", { class: "sub" });
  const top = stage("Teams", `${n} teams, rated from every box score this season and adjusted for opponent and home court.`, null,
    h("div", { class: "filters", style: "margin:18px 0 6px" }, seg, select, search, h("datalist", { id: "dl-teams" }, D.teamNames.map((t) => h("option", { value: t })))), hint, host);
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
      h("div", {}, h("h3", { text: team }), h("div", { class: "muted", text: `#${t.rank} · ${t.record} · ${t.conf}` })),
      h("div", { class: "bars" }, FACTORS.filter((k) => t[k] != null).map(bar)),
      h("div", {}, h("a", { class: "btn", href: "#rubric?" + new URLSearchParams({ team }), text: "Grade this team" })));
    profile.replaceChildren(card(null, null, body));
    requestAnimationFrame(() => requestAnimationFrame(() => body.classList.add("in")));
  };
  const pick = (name) => { team = name; map?.pick(name); show(); };

  const table = () => {
    const c = state.conf[D.sport.id], rows = D.teamNames.map((t) => D.teams[t]).filter((t) => !c || t.conf === c);
    const withBar = (k) => (t) => h("span", {}, fmt.num(t[k], STATS[k].d), h("span", { class: "cellbar", "aria-hidden": "true" }, h("i", { style: `width:${Math.round((D.pct[t.team][k] ?? 0) * 100)}%` })));
    list.replaceChildren(rows.length ? sortableTable([
      { key: "rank", label: "Rank", render: (t) => "#" + t.rank },
      { key: "team", label: "Team", render: (t) => h("b", { text: t.team }) },
      { key: "record", label: "Record", right: true, sort: (t) => { const [w, l] = String(t.record).split("-").map(Number); return w / (w + l || 1); } },
      { key: "conf", label: "Conf" },
      { key: "adjoe", label: "Offense", right: true, render: withBar("adjoe") },
      { key: "adjde", label: "Defense", right: true, render: withBar("adjde") },
      { key: "adjt", label: "Tempo", right: true, render: (t) => fmt.num(t.adjt) },
      { key: "sos", label: "Schedule", right: true, render: (t) => fmt.num(t.sos, 3) },
    ], rows, { sortKey: "rank", sortDir: 1, rowKey: (t) => t.team, detail: (t) => h("div", { class: "drill" },
      [["Offense", FACTORS.slice(0, 4)], ["Defense", FACTORS.slice(4)]].map(([title, ks]) => h("div", {}, h("h4", { text: title }),
        h("div", { class: "kv" }, ks.flatMap((k) => [h("span", { text: STATS[k].label }), h("span", { text: `${fmt.num(t[k], 1)}  #${D.pct[t.team][k] == null ? "—" : rankOf(D.pct[t.team][k], n)}` })])))),
      h("div", {}, h("a", { class: "btn", href: "#rubric?" + new URLSearchParams({ team: t.team }), text: "Grade this team" }))) }) : empty("No teams in this conference."));
  };
  show(); table();
  root.append(profile, h("div", { style: "height:16px" }), card("Every team", "Bars show the percentile, longer is better. Open a row for the four factors.", list));
  requestAnimationFrame(() => {
    map = teamMap(host, D, { conf, picked: team, onPick: pick });
    if (state.tilt === "tilt") map.tilt(true);
  });
}
