// The teams you follow: their games come first on Today, and Teams opens on one. Kept in this browser only,
// one list per sport. It moves games up the page and changes no number and no pick.
import { h } from "./util.js";
import { bump } from "./motion.js";

const KEY = "quant.follow";
let memory = null; // when the browser won't save, it still holds until the page closes
const load = () => { try { return JSON.parse(localStorage.getItem(KEY)) || memory || {}; } catch { return memory || {}; } };
export const following = (D) => new Set((load()[D.sport.id] || []).map(D.label).filter((t) => !D.teams || D.teams[t]));
export const yours = (set, g) => set.has(g.home) || set.has(g.away);

function toggle(D, team) {
  const all = load(), now = new Set((all[D.sport.id] || []).map(D.label)), on = !now.has(team);
  if (on) now.add(team); else now.delete(team);
  memory = { ...all, [D.sport.id]: [...now] };
  try { localStorage.setItem(KEY, JSON.stringify(memory)); } catch { /* kept in memory */ }
  document.dispatchEvent(new Event("follow"));
}

export function star(D, team) {
  const el = h("button", { type: "button", class: "star" }), draw = () => {
    const on = following(D).has(team);
    el.textContent = on ? "★" : "☆"; el.setAttribute("aria-pressed", String(on)); el.setAttribute("aria-label", `Follow ${team}`);
    el.title = on ? `Following ${team}. Its games come first on Today.` : `Follow ${team}: its games come first on Today`;
  };
  el.addEventListener("click", () => { toggle(D, team); draw(); bump(el); });
  draw();
  return el;
}
