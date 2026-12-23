// Motion, in one place. Every helper is a no-op (the final state, at once) when the reader
// asks for reduced motion, and nothing on the page depends on an animation having run.

export const reduced = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

// Run fn once, the first time el is on screen. Charts use it so they draw when seen.
let io;
const waiting = new WeakMap();
export function onView(el, fn) {
  if (!("IntersectionObserver" in window)) return fn();
  io ||= new IntersectionObserver((entries) => {
    for (const e of entries) {
      if (!e.isIntersecting) continue;
      io.unobserve(e.target);
      waiting.get(e.target)?.();
      waiting.delete(e.target);
    }
  }, { rootMargin: "0px 0px -6% 0px" });
  waiting.set(el, fn);
  io.observe(el);
}

// Mark el "in" when seen; css/app.css holds what that means (a bar grows, a line draws).
export function reveal(el) {
  el.classList.add("reveal");
  onView(el, () => el.classList.add("in"));
  return el;
}

// Roll the first number in el up from zero, keeping its sign, decimals and unit. Screen
// readers get the final text from the start.
export function countUp(el) {
  const text = el.textContent, m = /\d[\d,]*\.?\d*/.exec(text);
  if (!m || reduced() || /\d-\d/.test(text)) return;
  const end = Number(m[0].replace(/,/g, "")), d = (m[0].split(".")[1] || "").length;
  if (!end) return;
  onView(el, () => {
    const t0 = performance.now(), ms = 850;
    const step = (t) => {
      const k = Math.min(1, (t - t0) / ms), v = end * (1 - (1 - k) ** 4);
      if (!el.isConnected) return;
      const shown = m[0].includes(",") ? Math.round(v).toLocaleString("en-US") : v.toFixed(d);
      el.textContent = k < 1 ? text.replace(m[0], shown) : text;
      if (k < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  });
}

// A ball dropped from `height` px above where el rests: real free fall, each bounce keeping
// `keep` of the last one's height.
export function drop(el, { height, delay = 0, keep = 0.22, bounces = 3 }) {
  if (reduced() || !el.animate) return;
  const g = 2600; // px/s²
  const legs = [{ h: height, t: Math.sqrt((2 * height) / g) }];
  for (let i = 1, hh = height * keep; i <= bounces && hh > 1; i++, hh *= keep) legs.push({ h: hh, t: 2 * Math.sqrt((2 * hh) / g) });
  const total = legs.reduce((a, l) => a + l.t, 0), frames = [];
  let at = 0;
  legs.forEach((l, i) => {
    const n = i ? 6 : 8;
    for (let k = 0; k <= n; k++) {
      const u = k / n;
      const y = i ? l.h * 4 * u * (1 - u) : l.h * (1 - u * u);
      frames.push({ offset: Math.min(1, (at + l.t * u) / total), transform: `translateY(${-y.toFixed(1)}px)` });
    }
    at += l.t;
  });
  el.animate(frames, { duration: total * 1000, delay, fill: "backwards" });
}

// A little hop, for hovers and taps.
export function hop(el, px = 8) {
  if (reduced() || !el.animate) return;
  el.animate([{ transform: "translateY(0)" }, { transform: `translateY(${-px}px)`, easing: "cubic-bezier(.5,0,1,.6)" },
    { transform: "translateY(0)", easing: "cubic-bezier(0,.4,.5,1)" }, { transform: `translateY(${-px * 0.3}px)`, easing: "cubic-bezier(.5,0,1,.6)" }, { transform: "translateY(0)" }],
  { duration: 480, easing: "cubic-bezier(0,.4,.5,1)" });
}

// Depth on hover: the card leans toward the pointer. One listener for the whole page.
export function tilt() {
  if (!matchMedia("(hover: hover) and (pointer: fine)").matches) return;
  let last = null;
  const flat = (el) => { el.style.removeProperty("--rx"); el.style.removeProperty("--ry"); };
  document.addEventListener("pointermove", (e) => {
    const el = reduced() ? null : e.target.closest?.(".tilt");
    if (last && last !== el) flat(last);
    last = el;
    if (!el) return;
    const r = el.getBoundingClientRect();
    const x = (e.clientX - r.left) / r.width, y = (e.clientY - r.top) / r.height;
    el.style.setProperty("--ry", ((x - 0.5) * 7).toFixed(2) + "deg");
    el.style.setProperty("--rx", ((0.5 - y) * 7).toFixed(2) + "deg");
    el.style.setProperty("--mx", (x * 100).toFixed(0) + "%");
    el.style.setProperty("--my", (y * 100).toFixed(0) + "%");
  }, { passive: true });
}

// Swap the view with a cross-fade where the browser can.
export function swap(fn) {
  if (reduced() || !document.startViewTransition) return fn();
  const t = document.startViewTransition(fn);
  // A newer navigation skips this one; that is not an error.
  for (const p of [t.ready, t.finished, t.updateCallbackDone]) p.catch(() => {});
}

// Rearrange a list and let every item glide from where it was. Items carry data-key; new ones
// fade in. Off-screen items just move.
export function flip(list, change) {
  if (reduced() || !list.animate) return change();
  const seen = (r) => r.bottom > -200 && r.top < innerHeight + 200;
  const was = new Map([...list.querySelectorAll("[data-key]")].map((el) => [el.dataset.key, el.getBoundingClientRect()]).filter(([, r]) => r.width));
  change();
  for (const el of list.querySelectorAll("[data-key]")) {
    const a = was.get(el.dataset.key), b = el.getBoundingClientRect();
    if (!b.width || (!seen(b) && !(a && seen(a)))) continue;
    if (!a) { if (was.size) el.animate([{ opacity: 0, transform: "scale(.94)" }, { opacity: 1, transform: "none" }], { duration: 320, easing: "cubic-bezier(.2,.8,.2,1)" }); continue; }
    const dx = a.left - b.left, dy = a.top - b.top;
    if (Math.abs(dx) > 1 || Math.abs(dy) > 1) el.animate([{ transform: `translate(${dx}px, ${dy}px)` }, { transform: "none" }], { duration: 520, easing: "cubic-bezier(.2,.8,.2,1)" });
  }
}

// A ball rolls from one spot to another (px, in its own drawing), turning as far as it travels.
// `spin` is the part that turns.
export function roll(ball, spin, from, to, r, delay = 0) {
  if (reduced() || !ball.animate) return;
  const at = ([x, y]) => `translate(${x.toFixed(1)}px, ${y.toFixed(1)}px)`, dx = to[0] - from[0], ms = 700 + Math.min(900, Math.abs(dx) * 2.2);
  const hopUp = [(from[0] + to[0]) / 2, Math.min(from[1], to[1]) - Math.min(70, Math.abs(dx) * 0.22)];
  ball.animate([{ transform: at(from) }, { transform: at(hopUp), offset: 0.45 }, { transform: at(to) }], { duration: ms, delay, easing: "cubic-bezier(.45,.05,.3,1)", fill: "backwards" });
  spin?.animate([{ rotate: "0deg" }, { rotate: `${((dx / r) * 57.3).toFixed(0)}deg` }], { duration: ms, delay, easing: "cubic-bezier(.45,.05,.3,1)", fill: "both" });
}

// A quick swell, for a number that just changed.
export function bump(el) {
  if (reduced() || !el.animate) return;
  el.animate([{ transform: "scale(1.45)" }, { transform: "scale(1)" }], { duration: 600, easing: "cubic-bezier(.2,.8,.2,1)" });
}

// A card taking the weight of what just landed on it.
export function land(el) {
  if (reduced() || !el.animate) return;
  el.animate({ scale: ["1", ".965", "1.012", "1"] }, { duration: 380, easing: "ease-out" });
}

// A tile turning over, for a bet that just got its answer.
export function turn(el, delay = 0) {
  if (reduced() || !el.animate) return;
  el.animate([{ transform: "rotateX(180deg) scale(1.25)", background: "var(--axis)" }, { transform: "none" }], { duration: 620, delay, easing: "cubic-bezier(.2,.8,.2,1)", fill: "backwards" });
}

// Riffle through names like a departures board, slowing down, then settle on `last`.
export function riffle(el, names, last, ms = 1100) {
  if (reduced()) { el.textContent = last; return Promise.resolve(); }
  return new Promise((done) => {
    const t0 = performance.now();
    const next = () => {
      const k = (performance.now() - t0) / ms;
      if (k >= 1 || !el.isConnected) { el.textContent = last; bump(el); return setTimeout(done, 260); }
      el.textContent = names[Math.floor(Math.random() * names.length)];
      setTimeout(next, 45 + 190 * k * k);
    };
    next();
  });
}

// A card picked up off the page and turned over: the sheet is its back. One half turn, growing as it
// goes. `home`: the same turn the other way. The sheet can be used, or closed, in mid-air.
export function flight(card, sheet, home = false) {
  const a = card.getBoundingClientRect(), b = sheet.getBoundingClientRect();
  const face = card.cloneNode(true), flyer = document.createElement("div");
  for (const k of ["data-key", "href", "style"]) face.removeAttribute(k);
  face.classList.remove("tilt");
  Object.assign(flyer, { className: "flyer", popover: "manual", inert: true });
  flyer.setAttribute("aria-hidden", "true");
  flyer.style.cssText = `left:${a.left}px;top:${a.top}px;width:${a.width}px;height:${a.height}px`;
  flyer.append(face);
  document.body.append(flyer);
  flyer.showPopover(); // the top layer, over the sheet
  card.style.visibility = "hidden";
  sheet.classList.add("flying");
  const mix = (p, q, k) => p + (q - p) * k, smooth = (u) => (u < 0.5 ? 4 * u ** 3 : 1 - (2 - 2 * u) ** 3 / 2);
  const even = (u) => (1 - Math.cos(Math.PI * u)) / 2; // the turn is steadier than the growth, so it can be followed
  const mid = (r) => [r.left + r.width / 2, r.top + r.height / 2], [ax, ay] = mid(a), [bx, by] = mid(b);
  const N = 48, front = [], back = [];
  for (let i = 0; i <= N; i++) {
    const u = i / N, g = home ? 1 - smooth(u) : smooth(u), turn = 180 * (home ? 1 - even(u) : even(u)), up = Math.sin(Math.PI * u);
    const x = mix(ax, bx, g), y = mix(ay, by, g) - up * 24, w = mix(a.width, b.width, g), hh = mix(a.height, b.height, g);
    const face = (cx, cy, r, deg) => `translate(${(x - cx).toFixed(1)}px, ${(y - cy).toFixed(1)}px) perspective(1800px) rotateX(${(up * 13).toFixed(2)}deg) rotateY(${deg.toFixed(2)}deg) rotateZ(${(up * (home ? 2 : -2)).toFixed(2)}deg) scale(${(w / r.width).toFixed(4)}, ${(hh / r.height).toFixed(4)})`;
    const shows = Math.cos((turn * Math.PI) / 180) > 0;
    front.push({ transform: face(ax, ay, a, turn), opacity: shows ? 1 : 0 });
    back.push({ transform: face(bx, by, b, turn - 180), opacity: shows ? 0 : 1 });
  }
  const how = { duration: home ? 440 : 600, fill: "both" }, runs = [flyer.animate(front, how), sheet.animate(back, how)];
  // Home, the sheet stays turned away until its owner removes it.
  let air = true;
  const tidy = () => { if (!air) return; air = false; flyer.remove(); card.style.visibility = ""; sheet.classList.remove("flying"); if (!home) runs[1].cancel(); };
  const done = Promise.all(runs.map((r) => r.finished)).then(tidy, tidy);
  return { done, flying: () => air, cancel: () => { tidy(); runs.forEach((r) => r.cancel()); }, reverse: () => { home = true; runs.forEach((r) => { r.updatePlaybackRate(-1.6); }); } };
}

// Real glass bends what passes behind its edge. Chromium can run an SVG displacement over the
// backdrop, so there the header gets a rim that refracts; other browsers keep the plain blur.
export function lens(el) {
  if (!navigator.userAgentData || matchMedia("(prefers-reduced-transparency: reduce), (prefers-contrast: more)").matches) return;
  const NS = "http://www.w3.org/2000/svg", make = (tag, at) => { const n = document.createElementNS(NS, tag); for (const k in at) n.setAttribute(k, at[k]); return n; };
  const svg = make("svg", { width: 0, height: 0, "aria-hidden": "true", style: "position:absolute" });
  const filter = make("filter", { id: "lens", x: 0, y: 0, filterUnits: "userSpaceOnUse", "color-interpolation-filters": "sRGB" });
  const image = make("feImage", { x: 0, y: 0, result: "map", preserveAspectRatio: "none" });
  filter.append(image, make("feDisplacementMap", { in: "SourceGraphic", in2: "map", scale: 46, xChannelSelector: "R", yChannelSelector: "G" }));
  svg.append(filter); document.body.append(svg);
  const RIM = 20, cut = document.createElement("canvas"), ctx = cut.getContext("2d");
  const shape = () => {
    const w = Math.round(el.offsetWidth), h = Math.round(el.offsetHeight), R = Math.min(26, h / 2);
    if (!w || !h || (cut.width === w && cut.height === h)) return;
    cut.width = w; cut.height = h;
    // Red pushes sideways, green up and down; 128 leaves a pixel alone. Only the rim bends.
    const map = ctx.createImageData(w, h), d = map.data;
    for (let y = 0, i = 0; y < h; y++) for (let x = 0; x < w; x++, i += 4) {
      const qx = x + 0.5 - w / 2, qy = y + 0.5 - h / 2, ax = Math.abs(qx) - (w / 2 - R), ay = Math.abs(qy) - (h / 2 - R);
      const cx = Math.max(ax, 0), cy = Math.max(ay, 0), out = Math.hypot(cx, cy), deep = R - out - Math.min(Math.max(ax, ay), 0);
      const k = deep < RIM ? (1 - Math.max(deep, 0) / RIM) ** 2 : 0, nx = out ? cx / out : ax > ay ? 1 : 0, ny = out ? cy / out : ax > ay ? 0 : 1;
      d[i] = 128 - 127 * k * nx * Math.sign(qx); d[i + 1] = 128 - 127 * k * ny * Math.sign(qy); d[i + 2] = 128; d[i + 3] = 255;
    }
    ctx.putImageData(map, 0, 0);
    for (const n of [filter, image]) { n.setAttribute("width", w); n.setAttribute("height", h); }
    image.setAttribute("href", cut.toDataURL());
    el.style.setProperty("--lens", "blur(5px) url(#lens) saturate(1.2)");
  };
  new ResizeObserver(shape).observe(el);
}
