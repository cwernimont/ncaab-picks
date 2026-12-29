// Teams: the ratings behind every projection, as a map and a table.
import { h, fmt, card, empty, segmented, shortDate, stage, tipTime } from "../util.js";
import { STATS, rankOf } from "../stats.js";
import { teamMap } from "../viz/teammap.js";
import { crest } from "../crest.js";
import { fit, nearest } from "../jump.js";
import { hop } from "../motion.js";
import { sortableTable } from "./drill.js";
import { margin, outcome, phase, played, scoreOf } from "../score.js";
import { lineOf } from "../viz/gapboard.js";

const state = { tilt: "flat", conf: {}, q: "" };
const FACTORS = ["efg_o", "to_o", "orb_o", "ftr_o", "efg_d", "to_d", "orb_d", "ftr_d"];

// A team's next game and its last five, each a line with how it did against DraftKings' closing spread.
function lately(D, team) {
  const mine = [...D.games.map(played), ...(D.meta.preview || [])].filter((g) => g.home === team || g.away === team);
  const seen = new Set(), games = mine.filter((g) => !seen.has(String(g.id)) && seen.add(String(g.id))).sort((a, b) => b.tipoff.localeCompare(a.tipoff));
  const done = games.filter((g) => phase(g) === "final" && scoreOf(g)).slice(0, 5), next = games.filter((g) => ["live", "next"].includes(phase(g)) && g.date >= D.meta.today).at(-1);
  if (!done.length && !next) return null;
  const row = (g) => {
    const side = g.home === team ? "home" : "away", other = side === "home" ? g.away : g.home, hs = lineOf(g).home_spread, sc = scoreOf(g), ph = phase(g);
    const line = Number.isFinite(hs) ? (side === "home" ? hs : -hs) : null, m = sc?.final && line != null ? margin({ market: "spread", side, line }, sc) : null;
    const [us, them] = sc ? [sc[side], sc[side === "home" ? "away" : "home"]] : [];
    const where = g.neutral ? "vs" : side === "home" ? "vs" : "at", o = m == null ? null : outcome({ market: "spread", side, line }, sc);
    return { g, m, el: h("a", { class: `gl ${ph}`, "data-tone": m == null ? "ahead" : m > 0 ? "good" : m < 0 ? "bad" : "even", href: "#matchup?" + new URLSearchParams({ ...(D.home ? {} : { sport: D.sport.id }), game: g.id, away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 }) },
      crest(D, other, 36), h("div", { class: "gl-main" }, h("b", { text: sc?.final ? `${us > them ? "Won" : "Lost"} ${us}-${them} ${where} ${other}` : `${where === "at" ? "At" : "Against"} ${other}` }),
        h("small", { text: sc?.final ? shortDate(g.date) + (g.neutral ? ", neutral site" : "") : ph === "live" ? (sc ? `${us}-${them}, ${sc.text}` : "Under way") : `${g.date === D.meta.today ? "Today" : shortDate(g.date)}, ${tipTime(g.tipoff)}` })),
      h("div", { class: "sq-bet" }, h("b", {}, h("i", { class: "mark", "aria-hidden": "true", text: m == null ? "" : m > 0 ? "✓" : m < 0 ? "✕" : "" }), line == null ? "No line" : line === 0 ? "Even" : fmt.line(line)), o ? h("small", { class: "sq-note", text: o.text }) : null)) };
  };
  const rows = done.map(row), w = rows.filter((r) => r.m > 0).length, l = rows.filter((r) => r.m < 0).length, p = rows.filter((r) => r.m === 0).length;
  return h("div", { class: "lately" }, next ? [h("h4", { text: phase(next) === "live" ? "Playing now" : "Next" }), h("div", { class: "game-list" }, row(next).el)] : null,
    rows.length ? [h("h4", { style: next ? "margin-top:20px" : "" }, "Lately", w + l ? h("span", { text: `${w}-${l}${p ? `-${p}` : ""} against DraftKings' closing line` }) : null), h("div", { class: "game-list" }, rows.map((r) => r.el))] : null);
}

export default function render(root, D, params) {
  if (!D.teamNames.length) {
    root.append(stage("Teams", "Ratings appear here after the season's first games."));
    return;
  }
  const n = D.teamNames.length, byRank = [...D.teamNames].sort((a, b) => D.teams[a].rank - D.teams[b].rank);
  let team = D.teams[params.team] ? params.team : byRank[0];
  const confs = [...new Set(D.teamNames.map((t) => D.teams[t].conf))].filter(Boolean).sort();
  const conf = confs.includes(state.conf[D.sport.id]) ? state.conf[D.sport.id] : null;
  const host = h("div", { class: "map" }), profile = h("div"), seg = h("span"), list = h("div", { class: "fit" });
  let map;

  const select = h("select", { class: "input", "aria-label": "Conference" }, h("option", { value: "", text: "All conferences" }), confs.map((c) => h("option", { value: c, text: c, selected: c === conf })));
  select.addEventListener("change", () => { state.conf[D.sport.id] = select.value || null; map?.conf(select.value || null); table(); });
  const search = h("input", { class: "input", type: "search", placeholder: "Find a team…", "aria-label": "Find a team", value: "" }), found = h("p", { class: "sub found", role: "status" });
  // The map and the table narrow as you type; Enter picks the best match.
  let hits = null;
  const lookFor = () => {
    const q = search.value.trim(), score = (t) => fit(t, q, D.looks?.[t]?.[0]);
    hits = q ? byRank.filter(score).sort((a, b) => score(b) - score(a)) : null;
    map?.find(hits && new Set(hits)); table();
    const near = q && !hits.length ? nearest(byRank, q) : [];
    found.replaceChildren(...(!q ? [] : hits.length ? [`${hits.length} team${hits.length === 1 ? "" : "s"}. Enter picks ${hits[0]}.`] : [`No team called "${q}". `, ...near.map((t) => h("button", { type: "button", class: "btn", onclick: () => { search.value = ""; lookFor(); pick(t); } }, crest(D, t, 22), t))]));
  };
  search.addEventListener("input", lookFor);
  search.addEventListener("keydown", (e) => { if (e.key === "Enter" && hits?.length) { const t = hits[0]; search.value = ""; lookFor(); pick(t); } });
  const view = () => {
    seg.replaceChildren(segmented([["flat", "Flat"], ["tilt", "3D with tempo"]], state.tilt, (v) => { state.tilt = v; view(); map.tilt(v === "tilt"); }));
    hint.textContent = state.tilt === "tilt" ? "Drag to turn it. Nearer teams play slower, farther teams faster." : "Top right is good at both ends. Select a team to see why.";
  };
  const hint = h("p", { class: "sub" });
  const top = stage("Teams", `${n} teams, rated from every box score this season and adjusted for opponent and home court.`, null,
    h("div", { class: "filters", style: "margin:18px 0 6px" }, seg, select, search), found, hint, host);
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
      h("div", { class: "team-id" }, crest(D, team, 72), h("h3", { text: team }), h("div", { class: "muted", text: `#${t.rank} · ${t.record} · ${t.conf}` })),
      h("div", { class: "bars" }, FACTORS.filter((k) => t[k] != null).map(bar)),
      h("div", {}, h("a", { class: "btn", href: "#rubric?" + new URLSearchParams({ team }), text: "Grade this team" })));
    profile.replaceChildren(card(null, null, body, lately(D, team)));
    requestAnimationFrame(() => requestAnimationFrame(() => body.classList.add("in")));
  };
  const pick = (name) => { team = name; map?.pick(name); show(); hop(profile.querySelector(".crest"), 12); };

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
      h("div", {}, h("p", { class: "sub", text: `${t.conf} · tempo ${fmt.num(t.adjt)} · schedule ${fmt.num(t.sos, 3)}` }), h("a", { class: "btn", href: "#rubric?" + new URLSearchParams({ team: t.team }), text: "Grade this team" }))) }) : empty("No teams match."));
  };
  show(); table();
  const onScores = () => { if (!root.contains(profile)) return document.removeEventListener("scores", onScores); const old = profile.querySelector(".lately"), now = lately(D, team); if (old && now) old.replaceWith(now); };
  document.addEventListener("scores", onScores);
  root.append(profile, h("div", { style: "height:16px" }), card("Every team", (innerWidth < 700 ? "Points per 100 possessions, for and against." : "Bars show the percentile, longer is better.") + " Open a row for the four factors.", list));
  requestAnimationFrame(() => {
    map = teamMap(host, D, { conf, picked: team, onPick: pick });
    if (state.tilt === "tilt") map.tilt(true);
  });
}
