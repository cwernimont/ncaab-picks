// "I took it": the line and price the owner really got on a paper pick, next to the one the desk wrote down.
// Kept in this browser only (the repositories are public), with a copy button for the lab. It answers one
// question: does the edge survive the time it takes a person to place the bet? docs/ios-app/README.md, step 3.
import { h, fmt, card, resultBadge, shortDate, tile, tone } from "./util.js";
import { outcome, phase, scoreOf } from "./score.js";
import { badges, gameHref, versus } from "./betlist.js";
import { betBar } from "./viz/livebars.js";

const KEY = "quant.mine", ENOUGH = 50; // logged bets before the gap means anything
const load = () => { try { return JSON.parse(localStorage.getItem(KEY)) || {}; } catch { return {}; } };
const save = (all) => { try { localStorage.setItem(KEY, JSON.stringify(all)); } catch { return false; } document.dispatchEvent(new Event("mine")); return true; };
const keyOf = (D, p) => [D.sport.id, p.date, p.game_id, p.market, p.side].join("|");

const payout = (price) => (price > 0 ? price / 100 : 100 / -price);
const lineOf = (b, line) => (b.market === "total" ? String(line) : fmt.line(line));
const nameOf = (b, line) => `${b.market === "total" ? (b.side === "over" ? "Over" : "Under") : b.side === "home" ? b.home : b.away} ${lineOf(b, line)}`;
// Points the number you got is worse than ours (negative: better), and the same for the price in cents.
const slip = (b) => (b.side === "over" ? b.line - b.paper.line : b.paper.line - b.line);
const cents = (price) => (price > 0 ? price - 100 : price + 100); // -110 and +100 on one scale
const dearer = (b) => cents(b.paper.price) - cents(b.price);

const read = (text) => Number(text.trim().replace(/[−–]/g, "-").replace(/^PK$/i, "0") || NaN);
function lineError(p, text, v) {
  if (!Number.isFinite(v) || v * 2 % 1) return "Enter the line in points, like " + (p.market === "total" ? "142.5." : "+3.5.");
  if (p.market === "spread" && v && !/^[+\-−–]/.test(text.trim())) return "Start the line with + or −.";
  return Math.abs(v - p.line) > 20 ? "That's more than 20 points from the line we saw. Check it." : null;
}
const priceError = (text, v) => (!/^[+\-−–]\d+$/.test(text.trim()) || Math.abs(v) < 100 || Math.abs(v) > 2000 ? "Enter the price with its sign, like −110 or +105." : null);

// A number box with a step each way: an iPhone's number pad has no minus sign.
function stepper(label, value, step, show) {
  const input = h("input", { type: "text", autocomplete: "off", "aria-label": label, value: show(value) });
  const by = (d) => h("button", { type: "button", class: "btn", "aria-label": `${label} ${d > 0 ? "up" : "down"}`, text: d > 0 ? "+" : "−", onclick: () => { const v = read(input.value); input.value = show(step(Number.isFinite(v) ? v : value, d)); } });
  return { input, el: h("div", { class: "took-field" }, h("span", { text: label }), h("div", { class: "setup-row" }, by(-1), input, by(1))) };
}

let box = null;
function ask(D, p, key) {
  if (box) return;
  const old = load()[key], before = document.activeElement;
  const line = stepper("Line", old?.line ?? p.line, (v, d) => v + d / 2, (v) => lineOf(p, v).replace("PK", "0"));
  const price = stepper("Price", old?.price ?? p.price, (v, d) => { const c = cents(v) + d; return c >= 0 ? c + 100 : c - 100; }, fmt.price);
  const error = h("p", { class: "setup-note", role: "alert" });
  const form = h("form", {}, h("p", { text: `We wrote down ${nameOf(p, p.line)} at ${fmt.price(p.price)}. What did you get?` }), line.el, price.el, error,
    h("div", { class: "setup-row" }, h("button", { type: "submit", class: "btn go", text: "Save" }),
      old ? h("button", { type: "button", class: "btn", text: "Remove", onclick: () => { const all = load(); delete all[key]; save(all); box.close(); } }) : null,
      h("button", { type: "button", class: "btn", text: "Cancel", onclick: () => box.close() })),
    h("p", { class: "small", text: "This stays on this device. Nobody else sees it, and it changes no record on the site." }));
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const l = read(line.input.value), c = read(price.input.value), wrong = lineError(p, line.input.value, l) || priceError(price.input.value, c);
    if (wrong) { error.textContent = wrong; return; }
    const bet = { sport: D.sport.id, date: p.date, game_id: p.game_id, rule: p.rule, market: p.market, side: p.side, away: p.away, home: p.home, line: l, price: c,
      paper: { line: p.line, price: p.price, posted_at: p.posted_at }, at: old?.at || new Date().toISOString() };
    if (save({ ...load(), [key]: bet })) box.close(); else error.textContent = "This browser won't keep it. Private mode blocks saving.";
  });
  box = h("dialog", { class: "jump setup", "aria-labelledby": "took-title" }, h("h2", { id: "took-title", text: old ? "Your bet" : "I took it" }), form);
  box.addEventListener("click", (e) => { if (e.target === box) box.close(); });
  box.addEventListener("close", () => { box.remove(); box = null; if (before?.isConnected) before.focus(); });
  document.body.append(box);
  box.showModal();
}

// The button on a paper pick. Gone once the game is over, unless there is a bet to show.
export function tookButton(D, p) {
  const key = keyOf(D, p), el = h("div", { class: "took" });
  const draw = () => {
    const mine = load()[key], over = ["W", "L", "P", "void"].includes(p.result) || ["final", "off"].includes(phase(gameOf(D, p)));
    el.hidden = !mine && over;
    el.replaceChildren(h("button", { type: "button", class: "btn", onclick: (e) => { e.preventDefault(); e.stopPropagation(); ask(D, p, key); }, text: mine ? `You got ${lineOf(mine, mine.line)} at ${fmt.price(mine.price)}` : "I took it" }));
  };
  draw();
  const redraw = () => (el.isConnected ? draw() : document.removeEventListener("mine", redraw));
  document.addEventListener("mine", redraw);
  return el;
}

const gameOf = (D, b) => D.games.find((g) => g.date === b.date && String(g.id) === String(b.game_id)) || { id: b.game_id, tipoff: b.tipoff };
// Each bet with how it came out at your number and at ours.
function graded(D, b) {
  const sc = scoreOf(gameOf(D, b));
  if (!sc?.final) return { b };
  const pay = (line, price) => { const t = outcome({ ...b, line }, sc).tone; return { t, u: t === "W" ? payout(price) : t === "L" ? -1 : 0 }; };
  return { b, sc, mine: pay(b.line, b.price), ours: pay(b.paper.line, b.paper.price) };
}

function csv(D) {
  const cols = ["sport", "date", "game_id", "rule", "market", "side", "line", "price", "paper_line", "paper_price", "posted_at", "logged_at"];
  const rows = Object.values(load()).map((b) => [b.sport, b.date, b.game_id, b.rule, b.market, b.side, b.line, b.price, b.paper.line, b.paper.price, b.paper.posted_at, b.at]);
  return [cols, ...rows].map((r) => r.join(",")).join("\n") + "\n";
}

// Your bets next to the paper ones, for the Bets tab. Empty until one is logged.
export function myBets(D) {
  const host = h("div", { id: "mine" });
  const draw = () => {
    const rows = Object.values(load()).filter((b) => b.sport === D.sport.id).sort((a, b) => b.date.localeCompare(a.date) || b.at.localeCompare(a.at)).map((b) => graded(D, { ...b, away: D.label(b.away), home: D.label(b.home) }));
    if (!rows.length) return host.replaceChildren();
    const mean = (f) => rows.reduce((a, r) => a + f(r.b), 0) / rows.length, done = rows.filter((r) => r.mine), sum = (k) => done.reduce((a, r) => a + r[k].u, 0);
    const pts = mean(slip), c = mean(dearer), way = (v, unit) => (Math.abs(v) < 0.05 ? `the same ${unit === "pts" ? "line" : "price"}` : `${fmt.num(Math.abs(v))} ${unit} ${v > 0 ? "worse" : "better"}`);
    const copy = h("button", { type: "button", class: "btn", text: "Copy for the lab" });
    copy.addEventListener("click", async () => { try { await navigator.clipboard.writeText(csv(D)); copy.textContent = "Copied"; } catch { copy.textContent = "Couldn't copy. Tap again"; } setTimeout(() => { copy.textContent = "Copy for the lab"; }, 1800); });
    const el = card("Your bets", `What you really got next to what the desk wrote down. Kept on this device only.${rows.length < ENOUGH ? ` It takes about ${ENOUGH} to tell whether the difference costs you.` : ""}`,
      h("div", { class: "tiles" },
        tile("Logged", String(rows.length), `${done.length} finished`),
        tile("Your units", done.length ? fmt.units(sum("mine")) : "—", done.length ? `${fmt.units(sum("ours"))} at the desk's numbers` : "at your line and price", tone(done.length ? sum("mine") : null)),
        tile("Your line", way(pts, "pts"), `${Math.abs(pts) < 0.05 ? "as" : "than"} the desk's, on average`),
        tile("Your price", way(c, "cents"), `${Math.abs(c) < 0.05 ? "as" : "than"} the desk's, on average`)),
      h("div", { class: "bets" }, rows.slice(0, 30).map(({ b, mine }) => { const bar = betBar(D, gameOf(D, b), b, mine?.t); return h("div", { class: "bet" + (bar ? " scored" : "") }, badges(D, b),
        h("div", { class: "bet-main" }, h("a", { href: gameHref(D, b, gameOf(D, b)) }, h("b", { text: nameOf(b, b.line) }), " ", h("span", { class: "num", text: fmt.price(b.price) })), h("small", {}, versus(D, b), ` · ${shortDate(b.date)}`)),
        h("div", { class: "bet-res" }, resultBadge(mine?.t || (phase(gameOf(D, b)) === "off" ? "void" : "pending")), mine ? h("span", { class: "num", text: fmt.units(mine.u) }) : null),
        h("div", { class: "bet-more" }, h("small", { class: "num", text: `The desk had ${lineOf(b, b.paper.line)} at ${fmt.price(b.paper.price)}` }),
        h("div", { class: "took" }, h("button", { type: "button", class: "btn", "aria-label": `Change ${nameOf(b, b.line)}`, text: "Change", onclick: () => ask(D, { ...b, ...b.paper }, keyOf(D, b)) }))), bar); })),
      h("div", { class: "setup-row", style: "margin:12px 0 0" }, copy));
    el.style.marginBottom = "16px";
    host.replaceChildren(el);
  };
  draw();
  const redraw = () => (host.isConnected ? draw() : ["mine", "scores"].forEach((k) => document.removeEventListener(k, redraw)));
  ["mine", "scores"].forEach((k) => document.addEventListener(k, redraw));
  return host;
}
