// Put a sheet away by pulling it down, from anywhere on it, not just its top bar.
//   At the top of its content (or on the bar), the sheet follows the finger: past `FAR` or with a
//   flick it goes, short of that it springs back.
//   Scrolled down, the finger scrolls as usual. Only a hard swipe that runs to the bottom of the
//   screen closes it, so an ordinary flick back up the page never does.
import { reduced } from "./motion.js";

const FAR = 110, FLICK = 0.5;                                // px, px/ms
const HARD = { run: 0.34, end: 0.66, peak: 1.1, mean: 0.55 }; // shares of the screen, px/ms

export const hard = ({ run, end, peak, mean }, screen) => run > HARD.run * screen && end > HARD.end * screen && peak > HARD.peak && mean > HARD.mean;

//   A sideways swipe turns to the next or previous game (`turn`): the page follows the finger, and past
//   `ACROSS` or with a flick it goes. Not from the screen's edge, which is the phone's own Back, and not
//   on a chart or anything that scrolls sideways itself.
const ACROSS = 84, EDGE = 24;
const own = (t, el) => { for (let n = t; n && n !== el; n = n.parentElement) if (n.matches(".bell, [role='slider']") || (n.scrollWidth > n.clientWidth + 2 && /auto|scroll/.test(getComputedStyle(n).overflowX))) return true; return false; };

// close(speed): the sheet should go now; it may already be part of the way down (`translate`).
// turn: {page, can(by), go(by)}, by is 1 for the next game and -1 for the one before.
export function pullDown(el, bar, close, turn = null) {
  let s = null, pointer = null;
  const shift = (d) => { el.style.translate = d ? `0 ${d.toFixed(1)}px` : ""; el.style.setProperty("--pull", Math.min(1, d / innerHeight).toFixed(3)); };
  const back = () => {
    const d = s?.d;
    s = null;
    if (!d) return;
    shift(0);
    if (!reduced()) el.animate([{ translate: `0 ${d}px` }, { translate: "0 0" }], { duration: 420, easing: "cubic-bezier(.2,1.25,.35,1)" });
  };
  const speed = (now) => { const a = s.seen.find((p) => now.t - p.t <= 110) || s.seen.at(-1); return now.t > a.t ? (now.y - a.y) / (now.t - a.t) : 0; };
  const at = (e) => ({ x: e.changedTouches[0].clientX, y: e.changedTouches[0].clientY, t: e.timeStamp });

  // Let go sideways: on to the next game, or back to where it was.
  function settle(e) {
    const now = at(e), dx = now.x - s.x, by = dx < 0 ? 1 : -1, a = s.seen.find((p) => now.t - p.t <= 110) || s.seen[0], v = now.t > a.t ? (now.x - a.x) / (now.t - a.t) : 0;
    const go = e.type === "touchend" && turn.can(by) && (Math.abs(dx) > ACROSS || (Math.abs(dx) > 30 && v * dx > 0 && Math.abs(v) > FLICK)), x = parseFloat(turn.page.style.translate) || 0;
    s = null;
    turn.page.style.translate = "";
    if (go && reduced()) turn.go(by);
    else if (go) turn.page.animate([{ translate: `${x}px 0` }, { translate: `${-by * innerWidth}px 0`, opacity: 0.4 }], { duration: 150, easing: "ease-in" }).finished.then(() => turn.go(by), () => {});
    else if (x && !reduced()) turn.page.animate([{ translate: `${x}px 0` }, { translate: "0 0" }], { duration: 320, easing: "cubic-bezier(.2,1.2,.35,1)" });
  }
  function end(e) {
    if (!s) return;
    if (s.mode === "side" && s.across) return settle(e);
    const now = at(e), v = Math.max(speed(now), 0), peak = Math.max(s.peak, v), run = now.y - s.y, ms = Math.max(1, now.t - s.t);
    const far = s.mode === "drag" && !s.late && (s.d > FAR || (s.d > 24 && v > FLICK));
    const forced = s.mode !== "side" && hard({ run, end: now.y, peak, mean: run / ms }, innerHeight);
    if (e.type === "touchend" && (far || forced)) { s = null; close(Math.max(v, forced ? peak : 0)); } else back();
  }
  el.addEventListener("pointerdown", (e) => { pointer = e.pointerId; });
  el.addEventListener("touchstart", (e) => {
    // A second finger, a zoomed page or a control with its own drag is not a pull.
    if (e.touches.length > 1 || visualViewport?.scale > 1.05 || e.target.closest("input, select, textarea")) return back();
    const p = at(e);
    s = { ...p, mode: null, base: p.y, d: 0, peak: 0, seen: [p], bar: bar.contains(e.target), across: !!turn && p.x > EDGE && p.x < innerWidth - EDGE && !own(e.target, el) };
    // On the target, because a live score can redraw it away mid-pull and its touch would end unheard.
    for (const type of ["touchend", "touchcancel"]) e.target.addEventListener(type, end, { once: true });
  }, { passive: true });
  el.addEventListener("touchmove", (e) => {
    if (!s || (s.mode === "side" && !s.across) || e.touches.length > 1) return;
    const now = at(e), dx = now.x - s.x, dy = now.y - s.y, top = s.bar || el.scrollTop <= 0;
    s.peak = Math.max(s.peak, speed(now));
    s.seen.push(now);
    if (s.seen.length > 12) s.seen.shift();
    if (!s.mode) {
      // Claim the pull from its first move: a phone that has started to scroll won't hand it back.
      if (top && dy > Math.abs(dx) && e.cancelable) e.preventDefault();
      if (Math.hypot(dx, dy) < 7) return;
      s.mode = Math.abs(dx) > Math.abs(dy) ? "side" : top && dy > 0 ? "drag" : "scroll";
      if (s.mode === "drag") try { el.setPointerCapture(pointer); } catch {} // so a chart under the finger lets go
    } else if (s.mode === "scroll" && top && dy > 0) {
      Object.assign(s, { mode: "drag", base: now.y, late: true }); // scrolled to the top and still pulling
    }
    if (s.mode === "side" && s.across) {
      if (e.cancelable) e.preventDefault();
      turn.page.style.translate = `${(turn.can(dx < 0 ? 1 : -1) ? dx : dx * 0.25).toFixed(1)}px 0`; // the last game gives a little and holds
      return;
    }
    if (s.mode !== "drag") return;
    if (e.cancelable) e.preventDefault();
    s.d = Math.max(0, now.y - s.base);
    shift(s.d);
  }, { passive: false });
}
