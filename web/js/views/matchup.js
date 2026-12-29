import { comparison, finalScore, gameRows } from "../comparison.js";
import { bell } from "../viz/bell.js";
import { lineMoves } from "../viz/moves.js";
import { bump, countUp, reveal, riffle } from "../motion.js";
import { crest } from "../crest.js";
import { phase, scoreOf } from "../score.js";
import { advice, betsOn, pickNotes } from "../advice.js";
import { liveBars } from "../viz/livebars.js";
import { fit, nearest } from "../jump.js";
import { bothLately } from "../lately.js";
import { star } from "../following.js";
import { h, court, fmt, card, empty, fold, segmented, tipTime, shortDate, daysBetween } from "../util.js";
import { STATS, project, edgeProject, rankOf } from "../stats.js";
import { viewHead } from "../app.js";

const css = (n) => `var(${n})`;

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

// The biggest gaps between one team's offense and the other's defense, said in words. Percentiles, so 1 is
// the best in the league at that end; a gap under a third of the league isn't worth a sentence.
const SAY = {
  efg_o: [(o, d) => `${o} should find good shots`, (o, d) => `${d} should make shots hard`, "shooting", "defending shots"],
  to_o: [(o, d) => `${o} should keep the ball`, (o, d) => `${d} should force turnovers`, "holding on to the ball", "forcing turnovers"],
  orb_o: [(o, d) => `${o} should get second chances`, (o, d) => `${d} should clean the glass`, "offensive rebounding", "keeping teams off the glass"],
  ftr_o: [(o, d) => `${o} should get to the line`, (o, d) => `${d} should keep them off the line`, "getting to the line", "avoiding fouls"],
};
function mismatches(D, away, home) {
  const n = D.teamNames.length, out = [];
  for (const [o, d] of [[away, home], [home, away]]) for (const [ok, dk] of CLASHES) {
    const po = D.pct[o][ok], pd = D.pct[d][dk];
    if (po == null || pd == null || Math.abs(po - pd) < 1 / 3 || Math.max(po, pd) < 0.5) continue; // and the better one has to be good at it
    const [good, bad, what, stop] = SAY[ok], up = po > pd;
    out.push({ size: Math.abs(po - pd), team: up ? o : d, head: (up ? good : bad)(o, d), why: `${o} ranks #${rankOf(po, n)} at ${what}. ${d} ranks #${rankOf(pd, n)} at ${stop}.` });
  }
  return out.sort((a, b) => b.size - a.size).slice(0, 4);
}

function halfbar(p, side, color) {
  return h("div", { class: "halfbar " + side }, h("i", { class: "wide", style: `width:${Math.round((p ?? 0) * 100)}%;background:${color}` }));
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

// "No team called X", with the closest names one tap away.
function missing(D, typed, onChange) {
  return h("p", { class: "not-found", role: "alert" }, `No ${D.sport.name === "NBA" ? "NBA" : "Division I"} team called "${typed}".`,
    nearest(D.teamNames, typed).map((t) => h("button", { type: "button", class: "btn", onclick: () => onChange(t) }, crest(D, t, 22), t)));
}
function teamSelect(D, value, onChange, id, help) {
  const inp = h("input", { class: "input", list: id, value, placeholder: "Type a team…", "aria-label": id === "dl-away" ? "Road team" : "Home team", style: "min-width:220px" });
  const dl = h("datalist", { id }, D.teamNames.map((n) => h("option", { value: n })));
  inp.addEventListener("focus", () => inp.select());
  inp.addEventListener("change", () => {
    const exact = D.teamNames.find((t) => fit(t, inp.value, D.looks?.[t]?.[0]) === 6 || fit(D.fullName(t), inp.value) === 6);
    if (exact) { help.replaceChildren(); if (exact !== value) onChange(exact); else inp.value = value; } else if (inp.value) help.replaceChildren(missing(D, inp.value, onChange));
  });
  return h("span", {}, inp, dl);
}

const DONE = new Set(["STATUS_FINAL", "STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_CANCELLED", "STATUS_FORFEIT"]);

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
  const when = phase(g) === "next" ? tipTime(g.tipoff) : scoreOf(g)?.final ? "Final" : "Live";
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
    const p = { homePts: q.home_pts, awayPts: q.away_pts, poss: q.poss, margin: q.margin, total: q.total,
      oldMargin: q.rules?.margin, oldTotal: q.old_total ?? q.rules?.total };
    const edge = slate.proj_source === "edge";
    return {
      p, edgeP: edge ? p : live,
      source: slate.first_look ? "Model: a first look from last night's ratings · final numbers come with this morning's full update"
        : edge ? `Model: edge projection · frozen ${slate.date === D.meta.today ? "this" : "that"} morning`
        : `Model: efficiency projection · frozen ${slate.date === D.meta.today ? "this" : "that"} morning, before the edge model went live`,
    };
  }
  if (live) return { p: live, edgeP: live, source: "Model: edge projection · live from today's ratings" };
  return { p: project(H, A, D.lg, neutral, hca), edgeP: null, source: "Model: efficiency projection · edge team factors not published" };
}

// A game that has only a line yet (tomorrow's), with our number worked out here.
export function withOurs(D, g) {
  if (g.model || !D.lg || !D.teams[g.home] || !D.teams[g.away]) return g;
  const { p } = projection(D, D.teams[g.home], D.teams[g.away], g.neutral, D.meta.params.hca_eff ?? 0.014, null, g.date);
  return { ...g, proj: { away_pts: p.awayPts, home_pts: p.homePts }, model: { home_line: -p.margin, total: p.total }, hr: D.teams[g.home], ar: D.teams[g.away] };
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
    const ours = p.oldMargin ?? p.margin;  // the margin this rule was tested on
    const gap = ours + first.home_spread;  // > 0: the model likes the home side more than the book
    const side = gap >= 0 ? home : away;
    const line = gap >= 0 ? first.home_spread : -first.home_spread;
    const fires = Math.abs(gap) >= RULE.spread && Math.abs(first.home_spread) <= RULE.maxSpread && !tooBig(gap, "spread");
    const why = Math.abs(first.home_spread) > RULE.maxSpread ? `line past ${RULE.maxSpread}, rule skips`
      : tooBig(gap, "spread") ? `gap past ${RULE.maxGap.spread}, rule skips` : fires ? `gap ${RULE.spread}+: rule fires` : `below ${RULE.spread}`;
    rows.push(["Spread", `${p.oldMargin == null ? "model" : "rule's model"} ${home} ${fmt.line(+(-ours).toFixed(1))} vs ${fmt.line(first.home_spread)}`, `${side} ${fmt.line(line)} · gap ${fmt.num(Math.abs(gap))}`, why, fires]);
  }
  if (first.total != null) {
    const ours = p.oldTotal ?? p.total, gap = ours - first.total;  // the total this rule was tested on
    const fires = Math.abs(gap) >= RULE.total && !tooBig(gap, "total");
    const why = tooBig(gap, "total") ? `gap past ${RULE.maxGap.total}, rule skips` : fires ? `gap ${RULE.total}+: rule fires` : `below ${RULE.total}`;
    rows.push(["Total", `${p.oldTotal == null ? "model" : "rule's model"} ${fmt.num(ours)} vs ${first.total}`, `${gap >= 0 ? "Over" : "Under"} ${first.total} · gap ${fmt.num(Math.abs(gap))}`, why, fires]);
  }
  return h("div", { class: "paper-rule", role: "group", "aria-label": "Paper rule" },
    h("strong", {}, h("span", { class: "chip", text: "Edge rule" }),
      ` What our edge rule alone says about ${book || "DraftKings"}' first number. Other rules can still pick this game.`),
    rows.map(([name, model, side, why, fires]) => h("div", { class: "paper-rule-row" + (fires ? " fires" : "") },
      h("b", { text: name }), h("span", { text: model }), h("span", { class: "side", text: side }),
      h("span", { class: "why", text: (fires ? "✓ " : "") + why }))));
}

// `peek`: inside the home page's game preview (js/preview.js): one game, so no picker.
export default function render(root, D, params, { peek = false, redraw = () => dispatchEvent(new Event("hashchange")) } = {}) {
  if (!D.lg) {
    viewHead(root, "Matchup", "Compare any two teams.");
    return root.append(empty("Team ratings haven't been published yet."));
  }
  const names = D.teamNames;
  const upcoming = upcomingGames(D);
  // Default: the next game to tip; failing that the latest one already under way.
  const nextUp = upcoming.find((g) => phase(g) === "next") || upcoming.at(-1);
  let picked = params.game ? upcoming.find((g) => gameKey(g) === params.game) : null;
  if (!picked && params.game) { // a game that's over still has its page
    picked = [...D.games].reverse().find((g) => String(g.id) === params.game && D.teams[g.home] && D.teams[g.away]) || null;
    if (picked) upcoming.unshift(picked);
  }
  if (!picked && params.away && params.home && params.custom !== "1") {
    picked = upcoming.find((g) => g.away === params.away && g.home === params.home) || null;
  }
  const custom = !picked && (params.custom === "1" || (params.away && params.home) || !nextUp);
  if (!picked && !custom) picked = nextUp;

  let away = picked ? picked.away : D.teams[params.away] ? params.away : names[0];
  let home = picked ? picked.home : D.teams[params.home] ? params.home : names[1];
  const unknown = ["away", "home"].map((k) => [k, params[k]]).find(([, t]) => t && !D.teams[t]);
  let neutral = picked ? Boolean(picked.neutral) : params.neutral === "1";
  const update = () => D.go("matchup", { custom: 1, away, home, neutral: neutral ? 1 : 0 });
  const pick = (key) => {
    if (key === "custom") return D.go("matchup", { custom: 1, away, home, neutral: neutral ? 1 : 0 });
    const g = upcoming.find((x) => gameKey(x) === key);
    if (g) D.go("matchup", { game: key, away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 });
  };

  const help = h("div", { class: "help" }, unknown ? missing(D, unknown[1], (t) => { if (unknown[0] === "away") away = t; else home = t; update(); }) : null);
  // Two teams at random, riffled like a departures board. Pure play: no line, no bet.
  const surprise = async (btn) => {
    const two = [0, 0].map(() => names[Math.floor(Math.random() * names.length)]);
    if (two[0] === two[1]) two[1] = names[(names.indexOf(two[0]) + 1) % names.length];
    if (btn) btn.disabled = true;
    const at = [...root.querySelectorAll(".vs .name .t")];
    root.querySelectorAll(".vs .crest").forEach((c) => c.classList.add("spin"));
    await Promise.all([riffle(at[0], names, two[0], 900), riffle(at[1], names, two[1], 1300)]);
    if (root.contains(at[0])) D.go("matchup", { custom: 1, away: two[0], home: two[1], neutral: 1 });
  };
  // The game before and the one after, without opening the list.
  const step = (by) => {
    const to = picked ? upcoming[upcoming.indexOf(picked) + by] : null, name = by > 0 ? "Next game" : "Previous game";
    return picked ? h("button", { type: "button", class: "btn step", disabled: !to, title: to ? `${to.away} at ${to.home}` : name, "aria-label": to ? `${name}: ${to.away} at ${to.home}` : `${name}: none`, onclick: () => to && pick(gameKey(to)), text: by > 0 ? "›" : "‹" }) : null;
  };
  const controls = h("div", { class: "filters" },
    upcoming.length ? h("div", { class: "game-step" }, step(-1), gamePicker(D, upcoming, picked ? gameKey(picked) : "custom", pick), step(1)) : null,
    custom
      ? h("div", { class: "custom-pair" },
        teamSelect(D, away, (v) => { away = v; update(); }, "dl-away", help),
        h("span", { class: "muted", text: "at" }),
        teamSelect(D, home, (v) => { home = v; update(); }, "dl-home", help),
        segmented([["0", "Home court"], ["1", "Neutral"]], neutral ? "1" : "0", (v) => { neutral = v === "1"; update(); }),
        h("button", { class: "btn", type: "button", onclick: () => { [away, home] = [home, away]; update(); }, text: "⇄ Swap" }))
      : h("button", { class: "btn link-btn", type: "button", onclick: () => pick("custom"), text: "Custom matchup" }),
    h("button", { class: "btn surprise", type: "button", onclick: (e) => surprise(e.currentTarget), text: "Surprise me" }));

  if (unknown && !picked) return root.append(h("section", { class: "stage" }, court(), h("h2", { text: "Which team?" }), help, controls));
  const A = D.teams[away], H = D.teams[home];
  const hca = D.meta.params.hca_eff ?? 0.014;
  const sigma = D.meta.params.spread_sigma ?? 11;
  const same = (x) => x.date >= D.meta.today && x.home === home && x.away === away && Boolean(x.neutral) === neutral;
  // A slate game's projection was frozen this morning; prefer it to a live re-projection.
  const slate = picked && picked.proj ? picked : D.games.find((x) => same(x) && x.proj) || null;
  const { p, source, edgeP } = projection(D, H, A, neutral, hca, slate, picked ? picked.date : D.meta.today);
  const fav = p.margin >= 0 ? home : away;
  const g = picked && (picked.close || picked.first) ? picked : [...D.games, ...(D.meta.preview || [])].find((x) =>
    same(x) && (x.close || x.first));
  const mkt = g ? g.close || g.first : null;

  // Tomorrow's games carry only a line; our number for them is the live projection.
  const seen = g && (g.model ? g : { ...g, model: { home_line: -p.margin, total: p.total } });
  const bars = seen ? liveBars(D, seen, betsOn(D, seen, advice(D).get(g.date + ":" + g.id))) : null;
  const live = g ? scoreOf(g) : null, ph = g ? phase(g) : null;
  const curve = h("div"), final = g && finalScore(g.result) ? g : null, notes = g ? pickNotes(D, g) : [];
  // The big number is the real score once there is one; our projection steps down to a line of text.
  const now = h("div", { class: "now" }), big = [h("span"), h("span")], pts = h("div", { class: "pts" }, big[0], h("i", { text: "to" }), big[1]);
  const ours = [p.awayPts, p.homePts].map((v) => fmt.num(v, 0)), said = h("div", { class: "meta" });
  const drawNow = () => {
    const sc = g && scoreOf(g), show = sc ? [String(sc.away), String(sc.home)] : ours;
    now.replaceChildren(sc && !sc.final ? h("span", { class: "live" }, h("i"), sc.text) : sc ? "Final" : ph === "live" ? "Tipped, no live score. Our projection:" : "Our projection");
    big.forEach((el, k) => { if (el.textContent !== show[k]) { const first = !el.textContent; el.textContent = show[k]; if (!first) bump(el); } });
    pts.setAttribute("aria-label", `${sc ? "Score" : "Projected"}: ${away} ${show[0]}, ${home} ${show[1]}`);
    said.textContent = `${sc ? `We said ${ours.join("-")}: ` : ""}${fav} by ${fmt.num(Math.abs(p.margin))} · total ${fmt.num(p.total)} · ${fmt.num(p.poss)} possessions`;
  };
  drawNow();
  // A phone opens on the game, its bars and the mismatches; the curve and the rule wait behind a line each.
  const small = innerWidth < 700, dragged = live?.final ? "Where it landed" : "Drag the line", rule = paperRule(D, edgeP, g && g.first, home, away, g && g.book);
  const lineWords = h("p", { class: "sub", text: `${live?.final ? "The ball marks the real final margin on the model's spread of outcomes. " : ""}The curve is every final margin the model thinks possible, and the split is who covers at any number you pick. This is the model alone. The desk trusts only ${Math.round((D.meta.params.model_weight ?? 0.05) * 100)}% of a gap with the market, because the market is usually the one that's right.` });
  const drawBell = () => bell(curve, { margin: p.margin, sigma, home, away, market: mkt?.home_spread ?? null, actual: live?.final ? live.home - live.away : null });
  const side = (team, r, right, note) => h("div", { class: "side" + (right ? " right" : "") }, h("div", { class: "side-top" }, crest(D, team, 64), star(D, team)),
    h("div", { class: "name" }, h("span", { class: "t", text: team })), h("div", { class: "sub", text: `#${r.rank} · ${r.record} · ${r.conf}${note}` }));
  root.append(h("section", { class: "stage" }, court(), h("h2", { class: "sr", text: `${away} at ${home}` }), peek ? null : controls, help,
    h("div", { class: "vs" },
      side(away, A, false, ""),
      h("div", { class: "mid" },
        now, pts, said,
        mkt ? h("div", { class: "meta", text: `DraftKings ${g.close ? "" : "first seen "}· ${home} ${fmt.line(mkt.home_spread)}, total ${mkt.total ?? "—"}` })
          : picked ? h("div", { class: "meta", text: "No market line posted yet" }) : null),
      side(home, H, true, neutral ? "" : " · home")),
    h("div", { class: "proj-source", text: [picked ? `${dayLabel(picked.date, D.meta.today)} · ${ph === "live" ? "under way" : ph === "final" ? "final" : tipTime(picked.tipoff)}${picked.neutral ? " · neutral site" : ""}` : null, source].filter(Boolean).join(" · ") }),
    bars?.el,
    notes.length ? h("div", { class: "match-notes" }, notes) : null,
    small ? null : [h("h3", { text: dragged }), lineWords, curve, rule]));
  if (!small) requestAnimationFrame(drawBell);
  root.querySelectorAll(".vs .pts span").forEach(countUp);
  if (params.surprise) setTimeout(() => surprise(), 350);
  const onScores = () => {
    if (!root.contains(now)) return document.removeEventListener("scores", onScores);
    if (g && !live?.final && scoreOf(g)?.final) return redraw();
    drawNow();
    bars?.update();
    const box = root.querySelector(".match-notes"); if (box) box.replaceChildren(...pickNotes(D, g));
  };
  document.addEventListener("scores", onScores);
  const errors = () => comparison(gameRows({ ...g, model: { home_line: -p.margin, total: p.total } }, mkt), "Absolute errors in points");
  if (final && !small) root.append(card("How it finished", `${away} ${final.result.away_score}, ${home} ${final.result.home_score}`, errors()));

  if (g) {
    const spot = h("div");
    root.append(spot);
    lineMoves(D, g).then((el) => { if (el) { el.style.marginTop = "16px"; spot.replaceWith(el); } });
  }

  const legend = h("p", { class: "small muted", style: "margin:0 0 8px" },
    `Bars show ${D.sport.league} percentile (longer = better). The stronger value in each row is darker.`);

  const tilt = mismatches(D, away, home), words = card("The biggest mismatches", tilt.length ? "One team's offense against the other's defense, from this season's box scores. They describe the game. They aren't a bet." : "No offense here is far better or worse than the defense it faces.",
    tilt.length ? h("div", { class: "game-list" }, tilt.map((m) => h("div", { class: "gl flat" }, crest(D, m.team, 36), h("div", { class: "gl-main" }, h("b", { text: m.head }), h("small", { text: m.why }))))) : null);
  const both = bothLately(D, [away, home], g);
  for (const el of [words, both]) if (el) { el.style.marginTop = "16px"; root.append(el); }

  const grid = h("div", { class: "grid g2", style: "margin-top:16px" }), rest = h("div", { class: "grid g2" });
  grid.append(card(`When ${away} has the ball`, `${away} offense vs ${home} defense`,
    reveal(h("div", { class: "fly" }, CLASHES.map(([o, d, l]) => clashRow(D, away, home, o, d, l))))));
  grid.append(card(`When ${home} has the ball`, `${away} defense vs ${home} offense`,
    reveal(h("div", { class: "fly" }, CLASHES.map(([o, d, l]) => clashRow(D, away, home, d, o, l))))));
  for (const sec of SECTIONS) {
    rest.append(card(sec.title, sec.sub, sec === SECTIONS[0] ? legend : null,
      reveal(h("div", { class: "fly" }, sec.rows.map(([k]) => row(D, away, home, k))))));
  }
  if (small) root.append(h("div", { class: "folds" }, fold(dragged, () => { requestAnimationFrame(drawBell); return [lineWords, curve]; }, { open: Boolean(live?.final) }),
    rule ? fold("What our edge rule says", () => rule) : null, final ? fold("How close our number and DraftKings' came", errors) : null, fold("Every number, side by side", () => [grid, rest])));
  else { grid.append(...rest.children); root.append(grid); }
}
