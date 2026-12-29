// Where a game stands right now, in one place, so no two parts of the page disagree about it.
// The desk's files refresh hourly; between them the page reads ESPN's public scoreboard, the
// same feed the desk grades from. Live scores are for looking at: nothing here is a grade.
import { finalScore } from "./comparison.js";

const LIVE = new Set(["STATUS_IN_PROGRESS", "STATUS_HALFTIME", "STATUS_END_PERIOD"]);
const OFF = new Set(["STATUS_POSTPONED", "STATUS_CANCELED", "STATUS_CANCELLED", "STATUS_FORFEIT"]);
const feed = new Map(); // ESPN id -> {state: pre | in | post, home, away, period, clock, text}
const HOUR = 3600000;

// "next" (still to tip), "live", "final", "waiting" (over by the clock, score not in yet), "off".
export function phase(g, now = Date.now()) {
  if (finalScore(g.result)) return "final";
  const f = feed.get(String(g.id)), tip = Date.parse(g.tipoff);
  if (OFF.has(g.status) || f?.off) return "off";
  if (f?.state === "post") return "final";
  if (f?.state === "in") return "live";
  if (!(tip <= now)) return LIVE.has(g.status) ? "live" : "next";
  return now - tip < 2.4 * HOUR ? "live" : "waiting"; // no score to go by: past the usual length it is probably over
}
export const started = (g, now) => phase(g, now) !== "next";

// {away, home, final, text}, or null before the tip or when no score is known.
export function scoreOf(g) {
  if (finalScore(g.result)) return { away: g.result.away_score, home: g.result.home_score, final: true, text: "Final" };
  const f = feed.get(String(g.id));
  return f && f.state !== "pre" && !f.off ? { away: f.away, home: f.home, final: f.state === "post", text: f.text, period: f.period, clock: f.clock } : null;
}

// The game as played: once the feed has a final, wear it as the result until ours lands.
export function played(g) {
  const sc = finalScore(g.result) ? null : scoreOf(g);
  return sc?.final ? { ...g, result: { ...g.result, home_score: sc.home, away_score: sc.away }, early: true } : g;
}

// Points a bet is ahead of its number by (negative: behind).
export function margin(p, sc) {
  if (!sc || p?.line == null) return null;
  if (p.market === "total") return p.side === "over" ? sc.away + sc.home - p.line : p.line - sc.away - sc.home;
  return (p.side === "home" ? sc.home - sc.away : sc.away - sc.home) + p.line;
}
const pts = (x) => (Math.abs(x) % 1 ? Math.abs(x).toFixed(1) : String(Math.abs(x)));

// How a bet came out, the same weight for either answer. {tone, text}
export function outcome(p, sc) {
  const m = margin(p, sc);
  if (m == null) return null;
  return m === 0 ? { tone: "P", text: "Push" } : m > 0 ? { tone: "W", text: `Covered by ${pts(m)}` } : { tone: "L", text: `Missed by ${pts(m)}` };
}

// How a bet stands mid-game. A total is compared by pace, since points only ever go up.
export function standing(p, sc, minutes) {
  if (!sc || sc.final) return null;
  if (p.market !== "total") {
    const m = margin(p, sc);
    return m == null ? null : m === 0 ? "Right on the number" : m > 0 ? `Covering by ${pts(m)}` : `${pts(m)} short`;
  }
  const at = pace(sc, minutes);
  return at == null ? null : `On pace for ${Math.round(at)}`;
}
// Where the total ends up if both teams keep scoring like this. Null early on and in overtime.
export function pace(sc, minutes) {
  const len = minutes === 48 ? 12 : 20, periods = minutes / len;
  if (!sc.period || sc.period > periods) return null;
  const played = sc.period * len - (sc.clock ?? 0) / 60;
  return played < minutes * 0.2 ? null : ((sc.away + sc.home) * minutes) / played;
}

let timer = 0, watching = null, asOf = 0, fails = 0, failed = 0;
const GIVE_UP = 3; // failures in a row before we stop asking, until the page is opened or looked at again: a phone in a dead spot fails too
export const scoresAt = () => asOf;

async function read(D) {
  const day = D.meta.today.replace(/-/g, "");
  const r = await fetch(`https://site.api.espn.com/apis/site/v2/sports/basketball/${D.sport.espn}/scoreboard?dates=${day}${D.sport.espnQuery || ""}`, { signal: AbortSignal.timeout(15000) }); // a phone waking up can leave a request hanging
  if (!r.ok) throw new Error(r.status);
  let changed = false;
  const ours = new Map(D.games.map((g) => [String(g.id), g])), abbr = (t) => D.looks?.[t]?.[0];
  for (const e of (await r.json()).events || []) {
    const st = e.status || {}, teams = e.competitions?.[0]?.competitors || [], g = ours.get(String(e.id));
    // At a neutral site ESPN sometimes swaps home and away after we saved the game: read the score by team.
    const swapped = g && abbr(g.away) && abbr(g.away) !== abbr(g.home) && teams.find((c) => c.homeAway === "home")?.team?.abbreviation === abbr(g.away);
    const side = (k) => Number(teams.find((c) => c.homeAway === (swapped ? { home: "away", away: "home" }[k] : k))?.score);
    const now = { state: st.type?.state, off: OFF.has(st.type?.name), home: side("home"), away: side("away"), period: st.period, clock: st.clock, text: st.type?.state === "in" ? st.type.shortDetail : "Final" };
    if (now.off) now.home = now.away = 0; // a game called off may come without scores, and must still read as off
    if (!["pre", "in", "post"].includes(now.state) || !Number.isInteger(now.home) || !Number.isInteger(now.away)) continue;
    const was = feed.get(e.id);
    if (JSON.stringify(was) !== JSON.stringify(now)) { feed.set(e.id, now); changed ||= now.off || now.state !== "pre" || (was && was.state !== "pre"); }
  }
  asOf = Date.now();
  return changed;
}

// Keep one sport's scores fresh while its games are on and the page is in view; each change is
// announced as a "scores" event. If ESPN can't be reached or refuses (it turns automated browsers
// away) the page keeps our saved scores and tip times, and stops asking for now.
export function follow(D) {
  watching = D;
  clearTimeout(timer);
  if (D.missing || !D.sport.espn || fails >= GIVE_UP) return;
  const loop = async () => {
    if (watching !== D) return;
    const slate = D.games.filter((g) => g.date === D.meta.today), now = Date.now();
    const on = slate.some((g) => ["live", "waiting"].includes(phase(g)) || (phase(g) === "next" && Date.parse(g.tipoff) - now < 120000));
    if (on && !document.hidden) {
      try { if (await read(D) && watching === D) document.dispatchEvent(new CustomEvent("scores")); fails = 0; } catch { fails++; failed = Date.now(); /* saved scores and tip times still hold */ }
    }
    if (watching === D && fails < GIVE_UP) { clearTimeout(timer); timer = setTimeout(loop, 45000); }
  };
  loop();
}
document.addEventListener("visibilitychange", () => { if (!document.hidden && watching && Date.now() - asOf > 45000) { if (Date.now() - failed > 60000) fails = 0; follow(watching); } });
