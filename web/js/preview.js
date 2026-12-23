// The game preview: a sheet over the home page with everything Matchup knows about one game.
// Opening it adds a history entry at the same address, so Back (or a swipe on a phone) closes it.
import { h, clear } from "./util.js";
import { reduced } from "./motion.js";
import matchup from "./views/matchup.js";

const link = (D, g) => "#matchup?" + new URLSearchParams({ ...(D.home ? {} : { sport: D.sport.id }), game: g.id, away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 });
let box = null;

export const previewing = () => !!box;
// games: what the arrows step through. from: the square it grows out of.
export function preview(D, g, { games = [g], from = null, restore = false, closed } = {}) {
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
    if (by) { el.scrollTop = 0; history.replaceState({ ...history.state, peek: g.id }, ""); if (!reduced()) body.animate([{ opacity: 0, transform: `translateX(${by * 28}px)` }, { opacity: 1, transform: "none" }], { duration: 280, easing: "cubic-bezier(.2,.8,.2,1)" }); }
  }
  const leave = () => (history.state?.peek ? history.back() : shut());
  function shut() {
    if (box !== el) return;
    box = null;
    removeEventListener("popstate", shut); removeEventListener("hashchange", shut);
    const done = () => { el.close(); el.remove(); closed?.(g); };
    if (reduced()) done(); else { el.classList.add("going"); el.animate([{ opacity: 1 }, { opacity: 0, transform: "translateY(26px) scale(.98)" }], { duration: 170, easing: "ease-in", fill: "forwards" }).finished.then(done, done); }
  }
  addEventListener("popstate", shut); addEventListener("hashchange", shut);
  el.addEventListener("cancel", (e) => { e.preventDefault(); leave(); });
  el.addEventListener("click", (e) => { if (e.target === el) leave(); });
  el.addEventListener("keydown", (e) => { if (e.target.closest("input, select, .chart, [role='slider']")) return; if (e.key === "ArrowLeft") step(-1); if (e.key === "ArrowRight") step(1); });
  // On a phone, pull the top bar down to put it away.
  let y0 = null;
  bar.addEventListener("pointerdown", (e) => { if (e.pointerType !== "mouse" && !e.target.closest("a, button")) { y0 = e.clientY; bar.setPointerCapture(e.pointerId); } });
  bar.addEventListener("pointermove", (e) => { if (y0 != null) el.style.translate = `0 ${Math.max(0, e.clientY - y0)}px`; });
  const drop = (e) => { if (y0 == null) return; const far = e.clientY - y0 > 90; y0 = null; if (far) leave(); else el.style.translate = ""; };
  bar.addEventListener("pointerup", drop); bar.addEventListener("pointercancel", drop);

  if (!restore) history.pushState({ ...history.state, peek: g.id }, "");
  document.body.append(el);
  // A tooltip opened earlier would sit under the sheet: it comes back on top when next shown.
  document.querySelectorAll(".tooltip:popover-open").forEach((t) => t.hidePopover());
  el.showModal();
  x.focus({ preventScroll: true });
  draw();
  if (!reduced()) {
    const a = from?.getBoundingClientRect(), b = el.getBoundingClientRect();
    const start = a?.width ? `translate(${a.left + a.width / 2 - b.left - b.width / 2}px, ${a.top + a.height / 2 - b.top - b.height / 2}px) scale(${Math.max(0.2, a.width / b.width)}, ${Math.max(0.12, a.height / b.height)})` : "translateY(40px)";
    el.animate([{ transform: start, opacity: 0.2 }, { opacity: 1, offset: 0.35 }, { transform: "none", opacity: 1 }], { duration: 440, easing: "cubic-bezier(.2,.9,.25,1)" });
  }
}
