// Team crests: a disc in the team's color with its abbreviation, drawn here from ESPN's list
// (meta.json `looks`), so every team is recognizable without loading a logo.
import { h } from "./util.js";

const rgb = (hex) => [0, 2, 4].map((i) => parseInt(hex.slice(i, i + 2), 16));
const lum = (hex) => { const [r, g, b] = rgb(hex).map((v) => { v /= 255; return v <= 0.04 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4; }); return 0.2126 * r + 0.7152 * g + 0.0722 * b; };
const known = (hex) => /^[0-9a-f]{6}$/.test(hex || "");
const initials = (team) => team.split(/[\s-]+/).map((w) => w[0]).join("").slice(0, 3).toUpperCase();

// {abbr, color, alt, ink}. A near-white main color swaps with the second one.
const cache = new Map();
export function look(D, team) {
  const key = D.sport.id + team;
  if (cache.has(key)) return cache.get(key);
  let [abbr, color, alt] = D.looks?.[team] || [];
  if (!known(color)) color = known(alt) ? alt : "5b6780";
  if (known(alt) && lum(color) > 0.75 && lum(alt) < 0.6) [color, alt] = [alt, color];
  if (!known(alt) || alt === color) alt = "ffffff";
  const L = lum(color), out = { abbr: abbr || initials(team), color: "#" + color, alt: "#" + alt, ink: 1.05 / (L + 0.05) >= (L + 0.05) / 0.06 ? "#fff" : "#101828" };
  cache.set(key, out);
  return out;
}

// The team color, softened and moved until it shows on the light or dark glass.
export function bright(D, team, dark) {
  let c = rgb(look(D, team).color.slice(1));
  const lum = () => 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2], to = (v, k) => { c = c.map((q) => q + (v - q) * k); };
  to(lum(), 0.4);
  for (let i = 0; i < 14 && (dark ? lum() < 118 : lum() < 72); i++) to(255, 0.12);
  for (let i = 0; i < 14 && !dark && lum() > 150; i++) to(0, 0.1);
  return `rgb(${c.map(Math.round).join(",")})`;
}

export const abbr = (D, team) => look(D, team).abbr;
export function crest(D, team, size = 26) {
  const k = look(D, team);
  return h("span", { class: "crest", "aria-hidden": "true", style: `--s:${size}px;--c:${k.color};--alt:${k.alt};--t:${k.ink};--f:${[0.5, 0.5, 0.48, 0.4, 0.31][Math.min(4, k.abbr.length)]}`, text: k.abbr });
}
