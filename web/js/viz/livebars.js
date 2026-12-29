// The two bars at the top of a game: how the total is adding up, and who leads by how much, each
// against the number that was bet. Before the tip they show our projection in orange. While the game is
// on, green means the bet is winning right now and red that it isn't, so an over is red until the total
// passes its number and an under is green until it does. Words always say the same as the color.
import { h, fmt } from "../util.js";
import { abbr } from "../crest.js";
import { betText } from "../advice.js";
import { margin, outcome, pace, phase, scoreOf, standing } from "../score.js";

const pts = (x) => (Math.abs(x) % 1 ? Math.abs(x).toFixed(1) : String(Math.abs(x)));
const TONE = { 1: "good", 0: "even", [-1]: "bad" };

// What the total still needs. Points only ever go up, so an over that is in stays in.
function totalText(b, m, final) {
  if (m === 0) return "Right on the number";
  const over = b.side === "over";
  if (final) return `${m > 0 ? "Won" : "Lost"} by ${pts(m)}`;
  return over ? (m > 0 ? `Over is in, by ${pts(m)}` : `${pts(m)} more to go over`) : m > 0 ? `${pts(m)} points of room` : `Under is beaten, by ${pts(m)}`;
}

function gauge(kind, name) {
  const el = { fill: h("i", { class: "fill" }), hash: h("span", { class: "hash" }, h("b")), end: h("span", { class: "end" }), pace: h("span", { class: "pace", hidden: true }), bet: h("b"), state: h("span", { class: "state" }) };
  el.track = h("div", { class: "track-live", role: "img" }, kind === "spread" ? h("span", { class: "zero" }) : null, el.fill, el.pace, el.hash, el.end);
  el.foot = h("div", { class: "bar-foot" });
  el.root = h("div", { class: "live-bar " + kind }, h("div", { class: "bar-head" }, h("span", { class: "bar-name", text: name }), el.bet, el.state), el.track, el.foot);
  return el;
}
const put = (el, at) => { el.style.left = Math.max(0, Math.min(100, at)) + "%"; el.classList.toggle("far", at > 82); el.classList.toggle("near", at < 18); };

// How many points each half of a spread bar holds, and where a total bar ends.
const reach = (lead, need) => [10, 15, 20, 30, 40, 60, 90].find((v) => v >= Math.max(Math.abs(lead), Math.abs(need)) * 1.15) || 90;
const ceiling = (line, now) => Math.max(line * 1.22, now * 1.08);
const leader = (D, g, lead) => `${abbr(D, lead > 0 ? g.home : g.away)} by ${Math.abs(lead)}`;

// The same bar, small, for one bet in a list: the score, the number it bet as a tick, and how far apart
// they are. `grade` (W, L or P) sets a finished bet's color: the desk's own, or the early answer a list
// already shows. While the game is on, a spread is green or red by who is covering, and a total stays
// orange until it is decided, with a dotted tick where the pace ends up. Null when there is no score.
export function betBar(D, g, p, grade = p.result) {
  const sc = g?.home && scoreOf(g), m = margin(p, sc);
  if (!sc || m == null) return null;
  const total = p.market === "total", over = p.side === "over", settled = total && (over ? m > 0 : m < 0), on = total && !sc.final ? pace(sc, D.sport.minutes) : null;
  const tone = sc.final ? { W: "good", L: "bad" }[grade] || "even" : !total ? TONE[Math.sign(m)] : settled ? (over ? "good" : "bad") : "ahead";
  const lead = sc.home - sc.away, need = p.side === "home" ? -p.line : p.line, points = sc.home + sc.away;
  const span = reach(lead, need), top = Math.max(ceiling(p.line, points), Math.min(on || 0, p.line * 1.6) * 1.05), at = total ? (v) => (v / top) * 100 : (v) => 50 + (v / span) * 50;
  const end = at(total ? points : lead), from = total ? 0 : Math.min(50, end);
  const said = total ? `${points} points` : lead ? leader(D, g, lead) : "Tied", how = sc.final ? (total ? totalText(p, m, true) : outcome(p, sc).text) : total ? (settled || on == null ? totalText(p, m, false) : `On pace for ${Math.round(on)}`) : standing(p, sc, D.sport.minutes);
  const hash = h("span", { class: "hash" }), tip = h("span", { class: "end", text: said }), going = on == null ? null : h("span", { class: "pace" });
  put(hash, at(total ? p.line : need)); put(tip, end); if (going) put(going, at(on));
  return h("div", { class: `live-bar mini ${total ? "total" : "spread"}`, "data-tone": tone },
    h("div", { class: "bar-head" }, h("span", { class: "bar-name", text: sc.text }), h("b", { text: `${abbr(D, g.away)} ${sc.away}, ${abbr(D, g.home)} ${sc.home}` }), h("span", { class: "state", text: how })),
    h("div", { class: "track-live", role: "img", "aria-label": `${said}. The bet ${sc.final ? "was" : "is"} ${betText(D, g, p)}. ${how}` },
      total ? null : h("span", { class: "zero" }), h("i", { class: "fill", style: `left:${from}%;width:${total ? end : Math.abs(end - 50)}%` }), going, hash, tip));
}

// bets: advice.js betsOn(). Returns { el, update }, or null when the game has no line.
export function liveBars(D, g, bets) {
  if (!bets.spread && !bets.total) return null;
  const S = bets.spread && gauge("spread", "Spread"), T = bets.total && gauge("total", "Total"), key = h("p", { class: "bar-key" });
  let span = 0, top = 0;

  function dress(G, b, sc) {
    const m = b.side ? margin(b, sc) : null, tone = !sc ? "ahead" : m == null ? "even" : TONE[Math.sign(m)];
    G.root.dataset.tone = tone;
    G.bet.replaceChildren(h("small", { text: b.paper ? "Paper pick " : b.side ? "Our lean " : "" }), b.side ? betText(D, g, b) : "No lean");
    return m;
  }
  function spread(sc) {
    const b = bets.spread, m = dress(S, b, sc), ours = -g.model?.home_line;
    // The bar runs from a tied game toward whoever leads; the hash is the lead the home team needs.
    const lead = sc ? sc.home - sc.away : ours, need = -b.homeLine;
    span = Math.max(span, reach(lead || 0, need));
    const at = (v) => 50 + (v / span) * 50, end = at(lead || 0);
    S.fill.style.left = Math.min(50, end) + "%";
    S.fill.style.width = Math.abs(end - 50) + "%";
    put(S.hash, at(need)); put(S.end, end);
    S.hash.firstChild.textContent = need === 0 ? "Pick" : `${abbr(D, need > 0 ? g.home : g.away)} −${pts(need)}`;
    const who = Number.isFinite(lead) ? (Math.abs(lead) < 0.05 ? "Tied" : `${abbr(D, lead > 0 ? g.home : g.away)} by ${sc ? Math.abs(lead) : fmt.num(Math.abs(lead))}`) : "";
    S.end.textContent = who;
    S.state.textContent = !sc ? (ours == null || !b.side ? "" : `${fmt.num(Math.abs(b.gap))} apart`) : m == null ? "" : sc.final ? outcome(b, sc).text : m === 0 ? "Right on the number" : m > 0 ? `Covering by ${pts(m)}` : `${pts(m)} short`;
    S.foot.replaceChildren(h("span", { text: `← ${abbr(D, g.away)} leads` }), h("span", { text: `${abbr(D, g.home)} leads →` }));
    S.track.setAttribute("aria-label", `Spread: ${sc ? who : "we expect " + who}. The line is ${S.hash.textContent}. ${S.bet.textContent}. ${S.state.textContent}`);
  }
  function total(sc) {
    const b = bets.total, m = dress(T, b, sc), line = b.line, now = sc ? sc.home + sc.away : g.model?.total, p = sc && !sc.final ? pace(sc, D.sport.minutes) : null;
    top = Math.max(top, ceiling(line, now || 0), Math.min(p || 0, line * 1.6) * 1.05);
    const at = (v) => (v / top) * 100;
    T.fill.style.left = "0";
    T.fill.style.width = at(now || 0) + "%";
    put(T.hash, at(line)); put(T.end, at(now || 0));
    T.hash.firstChild.textContent = pts(line);
    T.end.textContent = now == null ? "" : sc ? String(now) : fmt.num(now);
    T.pace.hidden = p == null;
    if (p != null) put(T.pace, at(p));
    T.state.textContent = !sc ? (b.side ? `${fmt.num(Math.abs(b.gap))} apart` : "") : m == null ? "" : totalText(b, m, sc.final);
    T.foot.replaceChildren(h("span", { text: "0" }), h("span", {}, p != null ? [h("i", { class: "pace-key" }), `On pace for ${Math.round(p)}`] : ""));
    T.track.setAttribute("aria-label", `Total: ${now == null ? "no score yet" : sc ? now + " points" : "we expect " + fmt.num(now)}. The line is ${pts(line)}. ${T.bet.textContent}. ${T.state.textContent}${p == null ? "" : ". On pace for " + Math.round(p)}`);
  }
  const update = () => {
    const sc = scoreOf(g), ph = phase(g);
    if (S) spread(sc);
    if (T) total(sc);
    key.textContent = sc?.final ? "Green won, red lost." : sc ? "Green is winning right now, red isn't, so an over stays red until the total passes its line." : ph === "next" ? (innerWidth < 700 ? "Orange is our number, refitted once a day to the day's lines, so it can sit a little off the score above." : "Orange is the number we compare with the line: our projection, adjusted once a day to fit all of the day's lines, so it can sit a little off the score above. Once the game tips, the bars follow the real score.") : ph === "off" ? "This game was called off." : "No live score right now, so orange still shows what we expect.";
  };
  update();
  return { el: h("div", { class: "live-bars" }, S?.root, T?.root, key), update };
}
