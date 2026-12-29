// The game preview: a sheet over the home page with everything Matchup knows about one game.
// Opening it adds a history entry at the same address, so Back closes it, and so does a pull down
// from anywhere on a phone (js/pull.js). The sheet is the back of a game's square: opening turns the square over, closing turns it back.
import { h, clear } from "./util.js";
import { flight, land, reduced } from "./motion.js";
import { pullDown } from "./pull.js";
import matchup from "./views/matchup.js";

const link = (D, g) => "#matchup?" + new URLSearchParams({ ...(D.home ? {} : { sport: D.sport.id }), game: g.id, away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 });
let box = null;

export const previewing = () => !!box;
// games: what the arrows step through. from: the square it grows out of. home(g): the square to go back to.
export function preview(D, g, { games = [g], from = null, restore = false, home, closed } = {}) {
  if (box) return;
  const body = h("div", { class: "peek-body" }), full = h("a", { class: "btn", text: "Full page" }), nth = h("span", { class: "peek-n num" });
  const step = (by) => { const i = games.findIndex((x) => x.id === g.id), to = games[i + by]; if (to) { g = to; draw(by); } };
  const arrow = (by, text, label) => h("button", { type: "button", class: "btn", "aria-label": label, onclick: () => step(by), text });
  const prev = arrow(-1, "‹", "Previous game"), next = arrow(1, "›", "Next game");
  const x = h("button", { type: "button", class: "btn", "aria-label": "Close", onclick: () => leave(), text: "✕" });
  const bar = h("div", { class: "peek-bar" }, h("span", { class: "grip", "aria-hidden": "true" }), prev, next, nth, full, x);
  const el = box = h("dialog", { class: "peek", "aria-label": "Game preview" }, bar, body);

  function draw(by = 0) {
    el.setAttribute("aria-label", `${g.away} at ${g.home}`);
    clear(body);
    matchup(body, D, { game: g.id, away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 }, { peek: true, redraw: () => draw() });
    full.href = link(D, g);
    const i = games.findIndex((q) => q.id === g.id);
    prev.disabled = i <= 0; next.disabled = i < 0 || i >= games.length - 1;
    nth.textContent = games.length > 1 && i >= 0 ? `${i + 1} of ${games.length}` : "";
    if (by) { el.scrollTop = 0; history.replaceState({ ...history.state, peek: g.id }, ""); if (!reduced()) body.animate([{ opacity: 0, transform: `perspective(1600px) translateX(${by * 90}px) rotateY(${by * 24}deg)` }, { opacity: 1, transform: "perspective(1600px) translateX(0) rotateY(0deg)" }], { duration: 420, easing: "cubic-bezier(.2,.8,.2,1)" }); }
  }
  const here = location.hash;
  let trip = null, left = false, gone = null; // the opening flight; closing has begun; a pull already took it off
  const leave = () => { if (left) return; left = true; if (history.state?.peek) history.back(); else shut(); };
  const seen = (c) => { const r = c?.getBoundingClientRect(); return r?.width && el.showPopover && r.bottom > 0 && r.top < innerHeight ? c : null; };
  function shut() {
    if (box !== el) return;
    box = null; left = true;
    removeEventListener("popstate", shut); removeEventListener("hashchange", shut);
    const done = () => { el.close(); el.remove(); closed?.(g); };
    if (reduced()) return done();
    el.classList.add("going");
    // Following a link out: the squares are about to go, so there is nothing to turn back into.
    const card = location.hash === here ? seen(home?.(g)) : null;
    if (gone) gone.then(() => { done(); if (card) land(card); });
    else if (trip?.flying() && card) { trip.reverse(); trip.done.then(done); }
    else if (card) flight(card, el, true).done.then(done);
    else el.animate([{ opacity: 1 }, { opacity: 0, transform: "translateY(26px) scale(.98)" }], { duration: 170, easing: "ease-in", fill: "forwards" }).finished.then(done, done);
  }
  // Pulled down: it keeps the speed of the hand and drops off the bottom.
  function fling(speed) {
    if (left) return;
    trip?.cancel();
    if (!reduced()) {
      const y = parseFloat(el.style.translate.split(" ")[1]) || 0, to = y + innerHeight - el.getBoundingClientRect().top + 30;
      gone = el.animate([{ translate: `0 ${y}px` }, { translate: `0 ${to}px` }], { duration: Math.min(320, Math.max(170, (to - y) / Math.max(speed, 1))), easing: "cubic-bezier(.3,.5,.6,1)", fill: "forwards" }).finished.catch(() => {});
    }
    leave();
  }
  addEventListener("popstate", shut); addEventListener("hashchange", shut);
  el.addEventListener("cancel", (e) => { e.preventDefault(); leave(); });
  el.addEventListener("click", (e) => { if (e.target === el) leave(); });
  el.addEventListener("keydown", (e) => { if (e.target.closest("input, select, .chart, [role='slider']")) return; if (e.key === "ArrowLeft") step(-1); if (e.key === "ArrowRight") step(1); });
  pullDown(el, bar, fling, { page: body, can: (by) => !!games[games.findIndex((x) => x.id === g.id) + by] && games.some((x) => x.id === g.id), go: step });

  if (!restore) history.pushState({ ...history.state, peek: g.id }, "");
  document.body.append(el);
  // A tooltip opened earlier would sit under the sheet: it comes back on top when next shown.
  document.querySelectorAll(".tooltip:popover-open").forEach((t) => t.hidePopover());
  el.showModal();
  x.focus({ preventScroll: true });
  draw();
  if (reduced()) return;
  if (seen(from)) trip = flight(from, el);
  else el.animate([{ transform: "perspective(1600px) translateY(70px) rotateX(-26deg) scale(.9)", opacity: 0 }, { transform: "perspective(1600px) translateY(0) rotateX(0deg) scale(1)", opacity: 1 }], { duration: 480, easing: "cubic-bezier(.2,.9,.25,1)" });
}
