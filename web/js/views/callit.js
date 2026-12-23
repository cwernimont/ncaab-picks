// Call it: a finished game with the score hidden. Drag the ball to your call for the final margin,
// then see how it turned out next to our model's number and DraftKings' line. A game for the eye:
// nothing is bet, nothing is a streak, and a miss is shown as plainly as a hit.
import { h, fmt, stage, card, empty, segmented, longDate, tile, mean } from "../util.js";
import { crest, abbr } from "../crest.js";
import { finalScore } from "../comparison.js";
import { lineOf } from "../viz/gapboard.js";
import { callLine, sayMargin } from "../viz/callit.js";
import { bump } from "../motion.js";

const POOLS = [["all", "Any game"], ["last", "Last night"], ["big", "Spread 10+"], ["tight", "Spread under 4"]];
const state = { pool: {}, guess: {}, called: {} }; // per sport; guesses and calls by game id
const WHO = [["you", "You"], ["model", "Our model"], ["book", "DraftKings"]];
const pts = (x) => fmt.num(Math.abs(x)).replace(/\.0$/, "");
const its = (name) => name + (name.endsWith("s") ? "'" : "'s"); // DraftKings' line, FanDuel's line

// The running tally lives in this browser only: how far off each of the three was, on average, and the
// calls themselves, so a reload never offers a game whose score you have already seen.
const KEY = (sport) => `quant.callit.${sport}`;
function readTally(sport) {
  try { return { n: 0, miss: { you: 0, model: 0, book: 0 }, best: { you: 0, model: 0, book: 0 }, side: { right: 0, wrong: 0, push: 0 }, called: {}, ...JSON.parse(localStorage.getItem(KEY(sport)) || "{}") }; } catch { return readTally.blank(); }
}
readTally.blank = () => ({ n: 0, miss: { you: 0, model: 0, book: 0 }, best: { you: 0, model: 0, book: 0 }, side: { right: 0, wrong: 0, push: 0 }, called: {} });
const saveTally = (sport, t) => { try { localStorage.setItem(KEY(sport), JSON.stringify(t)); } catch { /* private mode: the tally lasts the visit */ } };

// A finished game we can grade all three on: a final, our frozen pre-game number and a DraftKings line.
const playable = (g) => finalScore(g.result) && lineOf(g).home_spread != null && g.proj?.margin != null;
const finalOf = (g) => g.result.home_score - g.result.away_score;

function score(g, guess) {
  const final = finalOf(g), line = lineOf(g).home_spread;
  const at = { you: guess, model: g.proj.margin, book: -line };
  const miss = Object.fromEntries(WHO.map(([k]) => [k, Math.abs(at[k] - final)]));
  const low = Math.min(...Object.values(miss));
  const best = WHO.map(([k]) => k).filter((k) => miss[k] - low < 0.05);
  // Your call against the line: the side your number was on, and the side the game finished on.
  const mineSide = Math.sign(guess + line), gameSide = Math.sign(final + line);
  const side = mineSide === 0 || gameSide === 0 ? "push" : mineSide === gameSide ? "right" : "wrong";
  return { final, line, at, miss, best, side, mineSide, gameSide };
}

export default function render(root, D, params) {
  const sport = D.sport.id;
  const games = D.games.filter(playable);
  if (!games.length) {
    root.append(stage("Call it", "Guess the final margin of a game that's already been played, then see how you did against our model and DraftKings."),
      empty("No finished games with a DraftKings line yet. Once a night of games is in, they show up here."));
    return;
  }
  const last = games.reduce((a, g) => (g.date > a ? g.date : a), "");
  // The desk's book, for words about every game at once (each game names its own book below).
  const count = games.reduce((m, x) => m.set(x.book, (m.get(x.book) || 0) + 1), new Map());
  const house = [...count].filter(([b]) => b).sort((a, b) => b[1] - a[1])[0]?.[0] || "DraftKings";
  const who = WHO.map(([k, label]) => [k, k === "book" ? house : label]);
  const pool = state.pool[sport] || "all";
  const inPool = (p) => (g) => p === "all" || (p === "last" && g.date === last) ||
    (p === "big" && Math.abs(lineOf(g).home_spread) >= 10) || (p === "tight" && Math.abs(lineOf(g).home_spread) < 4);
  const choices = games.filter(inPool(pool));
  state.guess[sport] ||= {};
  state.called[sport] ||= readTally(sport).called;
  const guesses = state.guess[sport], called = state.called[sport];
  // A game from a pool you haven't called yet (any from the pool once you've called them all), never
  // the one on screen when there's another.
  const fresh = (p, not) => {
    const from = games.filter(inPool(p)), others = from.filter((x) => String(x.id) !== not);
    const open = others.filter((x) => !(String(x.id) in state.called[sport]));
    const bag = open.length ? open : others.length ? others : from.length ? from : games;
    return String(bag[Math.floor(Math.random() * bag.length)].id);
  };
  const want = games.some((x) => String(x.id) === params.game) ? params.game : fresh(pool, null);
  const g = games.find((x) => String(x.id) === want);
  const id = String(g.id), next = () => D.go("callit", { game: fresh(pool, id) });
  // Write the chosen game into the address without a new history entry, so a redraw (a resize, a
  // theme switch) keeps it and the link shares it.
  if (params.game !== id) history.replaceState(history.state, "", "#callit?" + new URLSearchParams({ ...params, game: id }));
  const names = [g.away, g.home], short = [abbr(D, g.away), abbr(D, g.home)];
  let tally = readTally(sport);

  // ---- the stage: the two teams as they stood that day, then the line of margins ----
  const facts = tally.n ? [["Your calls", String(tally.n)], ["Your average miss", pts(tally.miss.you / tally.n) + " pts"], [`${its(house)} average miss`, pts(tally.miss.book / tally.n) + " pts"]] : null;
  const filters = h("div", { class: "filters", style: "margin:16px 0 4px" },
    segmented(POOLS, pool, (v) => { state.pool[sport] = v; D.go("callit", { game: fresh(v, id) }); }),
    h("span", { class: "small muted", text: `${choices.length} game${choices.length === 1 ? "" : "s"}` }));
  const side = (team, r, right) => h("div", { class: "side" + (right ? " right" : "") },
    crest(D, team, 56), h("div", { class: "name", text: team }),
    h("div", { class: "sub", text: r ? [r.rank ? `#${r.rank}` : null, r.record, r.conf].filter(Boolean).join(" · ") : "" }));
  const vs = h("div", { class: "vs callit-vs" }, side(g.away, g.ar, false),
    h("div", { class: "callit-at", text: g.neutral ? "vs." : "at" }), side(g.home, g.hr, true));
  const when = h("p", { class: "sub callit-when", text: `${longDate(g.date)}${g.neutral ? " · neutral court" : ""} · ranks and records as of tip-off` });
  const host = h("div", { class: "callit-host" });
  const actions = h("div", { class: "callit-actions" });
  const result = h("div", { class: "callit-result", "aria-live": "polite" });
  const top = stage("Call it", `A finished game, score hidden. Drag the ball to where you think it ended, then call it. You'll see the final next to our model's number and ${its(house)} line.`,
    facts, filters, vs, when, host, actions, result);
  root.append(top);

  let line;
  const draw = (still) => {
    const done = id in called;
    line = callLine(host, { short, names, value: guesses[id] ?? 0, onChange: (v) => { if (!(id in called)) guesses[id] = v; } });
    if (done) show(called[id], still);
    else actions.replaceChildren(
      h("button", { type: "button", class: "btn primary", onclick: () => call(), text: "Call it" }),
      h("button", { type: "button", class: "btn", onclick: next, text: "Skip this one" }),
      h("span", { class: "small muted", text: "Drag, tap or use the arrow keys. The line shows after you call it." }));
  };

  function call() {
    const guess = line.value, sc = score(g, guess);
    called[id] = guess;
    tally = readTally(sport);
    tally.n += 1;
    tally.called[id] = guess;
    for (const [k] of WHO) tally.miss[k] += sc.miss[k];
    for (const k of sc.best) tally.best[k] += 1;
    tally.side[sc.side] += 1;
    saveTally(sport, tally);
    show(guess, false);
    paintTally();
  }

  function show(guess, still) {
    const sc = score(g, guess), bk = g.book || house, book = g.close ? `${bk} close` : bk;
    line.reveal(sc.final, [
      { who: "You", at: sc.at.you, shape: "ring", best: sc.best.includes("you") },
      { who: "Our model", at: sc.at.model, shape: "diamond", best: sc.best.includes("model") },
      { who: book, at: sc.at.book, shape: "square", best: sc.best.includes("book") },
    ], still);
    const row = (label, value, off, best, extra) => h("div", { class: "callit-row" + (best ? " best" : "") },
      h("span", { class: "who", text: label }), h("b", { text: value }),
      h("span", { class: "off", text: off == null ? "" : off === 0 ? "dead on" : `${pts(off)} off` }),
      best ? h("span", { class: "tag", text: "✓ closest" }) : h("span"), extra ? h("small", { class: "muted", text: extra }) : null);
    const lineText = `${g.home} ${fmt.line(sc.line)}`;
    const sideName = (sgn) => (sgn > 0 ? g.home : g.away);
    const verdict = sc.side === "push"
      ? h("p", { class: "callit-side" }, sc.mineSide === 0 ? `Your call sat right on ${its(bk)} number (${lineText}), so it took no side.` : `The game landed exactly on ${its(bk)} number (${lineText}): a push.`)
      : h("p", { class: "callit-side" }, `Against ${its(bk)} line (${lineText}) your call was on the ${sideName(sc.mineSide)} side, and the game finished on the ${sideName(sc.gameSide)} side `,
        h("b", { class: sc.side === "right" ? "tone-up" : "tone-down", text: sc.side === "right" ? "✓ right side" : "✕ wrong side" }), ".");
    result.replaceChildren(
      h("div", { class: "callit-score" },
        h("div", { class: "final-line" }, h("span", { class: "muted", text: "Final" }),
          h("b", { text: `${g.away} ${g.result.away_score}, ${g.home} ${g.result.home_score}` })),
        row("You", sayMargin(sc.at.you, names), sc.miss.you, sc.best.includes("you")),
        row("Our model", sayMargin(Math.round(sc.at.model * 10) / 10, names), sc.miss.model, sc.best.includes("model"), `${g.proj_source === "edge" ? "edge" : "efficiency"} model, frozen before tip-off`),
        row(book, lineText, sc.miss.book, sc.best.includes("book"))),
      verdict);
    actions.replaceChildren(
      h("button", { type: "button", class: "btn primary", onclick: next, text: "Next game" }),
      h("a", { class: "btn", href: "#matchup?" + new URLSearchParams({ game: id, ...(D.home ? {} : { sport }) }), text: "Open this game" }));
    if (!still) { const b = actions.querySelector(".primary"); setTimeout(() => b?.focus({ preventScroll: true }), 50); }
  }

  // ---- how the three are doing, in this browser, and across every game here ----
  const board = h("div");
  const paintTally = () => {
    const t = readTally(sport), n = t.n;
    const avg = (k) => (n ? pts(t.miss[k] / n) : "—");
    const sides = t.side.right + t.side.wrong;
    const seasonMiss = (f) => mean(games.map((x) => Math.abs(f(x) - finalOf(x))));
    board.replaceChildren(card("Your calls so far", n ? `${n} game${n === 1 ? "" : "s"}, kept in this browser only.` : "Nothing called yet. Your average miss builds up here as you go.",
      h("div", { class: "tiles" },
        who.map(([k, label]) => tile(`${label}: average miss`, n ? avg(k) + " pts" : "—", n ? `closest in ${t.best[k]} of ${n}` : null))),
      n ? h("p", { class: "sub", text: sides ? `Against the line your calls landed on the right side ${t.side.right} time${t.side.right === 1 ? "" : "s"} and the wrong side ${t.side.wrong}${t.side.push ? `, with ${t.side.push} on the number` : ""}. Break-even for a bettor at standard prices is 52.4%.` : "" }) : null,
      h("p", { class: "sub", text: `Across all ${games.length} finished games here, ${its(house)} line missed the final by ${pts(seasonMiss((x) => -lineOf(x).home_spread))} points on average and our model by ${pts(seasonMiss((x) => x.proj.margin))}. Basketball is noisy: even the best number in the building is usually off by a lot.` }),
      n ? h("button", { type: "button", class: "btn", style: "margin-top:12px", onclick: () => { saveTally(sport, readTally.blank()); state.called[sport] = {}; state.guess[sport] = {}; D.go("callit", { game: fresh(pool, id) }); }, text: "Start over" }) : null));
    const v = board.querySelector(".tile-value");
    if (v && n) bump(v);
  };
  root.append(board);
  paintTally();
  draw(true);
}
