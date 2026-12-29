// Quick jump: "/" or Ctrl/Cmd+K anywhere, then type a team, a game or a page.
import { h, tipTime } from "./util.js";
import { crest } from "./crest.js";

const plain = (t) => t.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase().replace(/[^a-z0-9& ]/g, "");
const pairs = (t) => new Set(Array.from({ length: Math.max(0, t.length - 1) }, (_, i) => t.slice(i, i + 2)));

// How well a name answers what was typed: 0 is no match.
export function fit(name, typed, abbr = "") {
  const n = plain(name), q = plain(typed).trim();
  if (!q) return 0;
  if (n === q || abbr.toLowerCase() === q) return 6;
  if (n.startsWith(q)) return 5;
  if (n.split(" ").some((w) => w.startsWith(q))) return 4;
  if (n.includes(q)) return 3;
  return 0;
}
// The closest names, for when nothing matches outright.
export function nearest(names, typed, n = 3) {
  const q = pairs(plain(typed));
  return names.map((name) => { const p = pairs(plain(name)); let same = 0; for (const x of q) same += p.has(x); return [name, fit(name, typed) || (2 * same) / (q.size + p.size || 1)]; })
    .filter(([, v]) => v > 0.2).sort((a, b) => b[1] - a[1] || a[0].length - b[0].length).slice(0, n).map(([name]) => name);
}

let box = null;
export function jump(D, views) {
  if (box) return;
  const before = document.activeElement;
  const input = h("input", { class: "jump-in", type: "text", placeholder: "Team, game or page", "aria-label": "Jump to a team, game or page", autocomplete: "off", role: "combobox", "aria-expanded": "true", "aria-controls": "jump-list" });
  const list = h("div", { class: "jump-list", id: "jump-list", role: "listbox" });
  box = h("dialog", { class: "jump", "aria-label": "Quick jump" }, input, list);
  let rows = [], at = 0;
  const go = (r) => { box.close(); r.run(); };
  const all = D.missing ? [] : [
    ...[...D.games.filter((g) => g.date === D.meta.today), ...(D.meta.preview || [])].map((g) => ({ kind: g.date === D.meta.today ? "Today" : "Tomorrow", name: `${g.away} at ${g.home}`, note: tipTime(g.tipoff), team: g.home, bonus: -0.1,
      run: () => D.go("matchup", { game: g.id, away: g.away, home: g.home, neutral: g.neutral ? 1 : 0 }) })),
    ...D.teamNames.map((t) => ({ kind: "Team", name: D.fullName(t), note: `#${D.teams[t].rank} · ${D.teams[t].record}`, team: t, abbr: D.looks?.[t]?.[0], bonus: 0.5, run: () => D.go("teams", { team: t }) })),
  ];
  const pages = [...views.map(([id, label]) => ({ kind: "Page", name: label, bonus: 0.2, run: () => D.go(id) })),
    { kind: "Play", name: "Surprise matchup", note: "two teams, no bet attached", bonus: 0.2, run: () => D.go("matchup", { surprise: Date.now() % 1e6 }) }];
  const mark = () => {
    [...list.querySelectorAll("button")].forEach((b, i) => { b.setAttribute("aria-selected", String(i === at)); if (i === at) { b.scrollIntoView({ block: "nearest" }); input.setAttribute("aria-activedescendant", b.id); } });
  };
  const draw = () => {
    const q = input.value.trim();
    rows = q ? [...all, ...pages].map((r) => [r, fit(r.name, q, r.abbr) ]).filter(([, v]) => v).sort((a, b) => b[1] + b[0].bonus - a[1] - a[0].bonus).slice(0, 9).map(([r]) => r) : pages;
    if (!rows.length) rows = nearest(D.teamNames || [], q).map((t) => all.find((r) => r.kind === "Team" && r.team === t));
    at = 0;
    list.replaceChildren(...(rows.length ? rows.map((r, i) => h("button", { type: "button", id: "jump-" + i, role: "option", tabindex: -1, onclick: () => go(r), onpointermove: () => { if (at !== i) { at = i; mark(); } } },
      r.team ? crest(D, r.team, 28) : h("span", { class: "crest page", "aria-hidden": "true", text: r.name[0] }), h("b", { text: r.name }), h("small", { text: [r.kind, r.note].filter(Boolean).join(" · ") }))) : [h("p", { text: `Nothing called "${q}" here.` })]));
    mark();
  };
  input.addEventListener("input", draw);
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && rows[at]) { e.preventDefault(); return go(rows[at]); }
    if (!["ArrowDown", "ArrowUp"].includes(e.key) || !rows.length) return;
    e.preventDefault(); at = (at + (e.key === "ArrowDown" ? 1 : rows.length - 1)) % rows.length; mark();
  });
  box.addEventListener("click", (e) => { if (e.target === box) box.close(); });
  box.addEventListener("close", () => { box.remove(); box = null; before?.focus?.({ preventScroll: true }); });
  document.body.append(box);
  draw();
  box.showModal();
  input.focus();
}
