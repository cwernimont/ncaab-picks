// Keeping an open app current. On the Home Screen there is no browser bar and so no way to reload: pulling the
// page down does it here. While the page is on screen it also asks every few minutes whether the desk has
// published, and offers the new numbers instead of moving the page under a reader's thumb.
import { h } from "./util.js";
import { reduced } from "./motion.js";

const FAR = 74, GIVE = 130, EVERY = 3 * 60_000; // px to let go at, the most the page gives, and how often to ask
const installed = () => navigator.standalone === true || matchMedia("(display-mode: standalone)").matches;
const busy = () => document.querySelector("dialog[open], .more-menu:not([hidden])");

// newer(): is there something newer to show? renew(): show it; resolves to the line to say.
export function keepFresh({ newer, renew }) {
  const ball = document.querySelector("#brand .logo").cloneNode(true), word = h("span"), pill = h("div", { class: "fresh", role: "status" }, ball, word);
  const offer = h("button", { type: "button", class: "fresh offer", hidden: true }, "New numbers", h("b", { text: "Show" }));
  document.body.append(pill, offer);
  let s = null, wait = 0, working = false;
  const view = () => document.querySelector("#view");
  const say = (text, on = true) => { if (text) word.textContent = text; pill.classList.toggle("on", on); };
  const slide = (d) => { view().style.translate = d ? `0 ${d.toFixed(1)}px` : ""; };
  const rest = () => { const v = view(), d = parseFloat(v.style.translate.split(" ")[1]) || 0; slide(0); if (d && !reduced()) v.animate([{ translate: `0 ${d}px` }, { translate: "0 0" }], { duration: 380, easing: "cubic-bezier(.2,1.1,.35,1)" }); };

  async function go() {
    if (working) return;
    working = true;
    offer.hidden = true;
    clearTimeout(wait);
    pill.classList.add("spin");
    say("Checking");
    const said = await renew().catch(() => "That didn't work. Try again.");
    pill.classList.remove("spin");
    say(said);
    wait = setTimeout(() => say("", false), 2600);
    working = false;
  }
  offer.addEventListener("click", go);

  addEventListener("touchstart", (e) => {
    s = null;
    if (!installed() || working || scrollY > 0 || e.touches.length > 1 || visualViewport?.scale > 1.05 || busy() || e.target.closest?.("input, select, textarea, canvas, .bell, .tabs, [role='slider']")) return;
    s = { x: e.touches[0].clientX, y: e.touches[0].clientY, d: 0, on: false };
  }, { passive: true });
  addEventListener("touchmove", (e) => {
    if (!s) return;
    const dx = e.touches[0].clientX - s.x, dy = e.touches[0].clientY - s.y;
    if (!s.on && (dy <= 0 || Math.abs(dx) > dy || e.touches.length > 1)) { if (Math.hypot(dx, dy) > 6) s = null; return; }
    if (e.cancelable) e.preventDefault(); // from the first move down: a phone that has started its own bounce won't hand it back
    if (!s.on && dy < 8) return;
    if (!s.on) { s.on = true; clearTimeout(wait); }
    s.d = GIVE * (1 - Math.exp(-(dy - 8) / GIVE));
    slide(s.d);
    ball.style.rotate = `${(s.d * 4).toFixed(0)}deg`;
    say(s.d >= FAR ? "Let go to update" : "Pull to update", s.d > 14);
  }, { passive: false });
  const end = (e) => {
    const was = s;
    s = null;
    if (!was?.on) return;
    rest();
    ball.style.rotate = "";
    if (e.type === "touchend" && was.d >= FAR) go(); else say("", false);
  };
  addEventListener("touchend", end);
  addEventListener("touchcancel", end);

  setInterval(async () => { if (!document.hidden && !working && offer.hidden && await newer().catch(() => false)) offer.hidden = false; }, EVERY);
  return { taken: () => { offer.hidden = true; } };
}
