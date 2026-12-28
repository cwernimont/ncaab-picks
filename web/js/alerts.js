// Phone alerts, set up by the desk's owner. The phone makes its own key pair and subscription and packs
// them into one code; pasted into GitHub as the PHONE_ALERTS secret, it lets quant/betting/alerts.py
// reach this phone. The code is never shown, stored or sent anywhere: it goes to the clipboard, once.
import { h } from "./util.js";
import { cardPicks } from "./rules.js";
import { SPORTS } from "./sports.js";

const b64 = (bytes) => btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
const can = () => "serviceWorker" in navigator && "PushManager" in window && "Notification" in window;
const current = async () => (can() ? (await (await navigator.serviceWorker.getRegistration())?.pushManager.getSubscription()) || null : null);

// A tapped alert, when the app is already open, arrives here as the page to show.
export function onAlert(open) {
  if ("serviceWorker" in navigator) navigator.serviceWorker.addEventListener("message", (e) => { if (/^#[a-z]/.test(e.data?.open || "")) open(e.data.open); });
}

// Runs inside the tap: iPhones only ask for permission straight from one.
async function makeCode() {
  await caches.delete("alerts").catch(() => {}); // what an old code brought says nothing about the new one
  forget();
  if (await Notification.requestPermission() !== "granted") throw new Error("Alerts are blocked for this app. Allow them in your phone's Settings, under Notifications, then try again.");
  await navigator.serviceWorker.register("sw.js");
  const reg = await navigator.serviceWorker.ready;
  await (await reg.pushManager.getSubscription())?.unsubscribe(); // a subscription is tied to the key it was made with
  const pair = await crypto.subtle.generateKey({ name: "ECDSA", namedCurve: "P-256" }, true, ["sign"]);
  const sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: await crypto.subtle.exportKey("raw", pair.publicKey) });
  const { d } = await crypto.subtle.exportKey("jwk", pair.privateKey);
  return b64(new TextEncoder().encode(JSON.stringify({ endpoint: sub.endpoint, p256dh: b64(sub.getKey("p256dh")), auth: b64(sub.getKey("auth")), key: d })));
}

function copier(label, text) {
  const b = h("button", { type: "button", class: "btn", text: label });
  b.addEventListener("click", async () => {
    try { await navigator.clipboard.writeText(text); b.textContent = "Copied"; setTimeout(() => { b.textContent = label; }, 1800); } catch { b.textContent = "Couldn't copy. Tap again"; }
  });
  return b;
}

// Alerts can stop without anyone being told: a push service accepts them for a phone it can no longer reach.
// The phone knows what arrived (sw.js) and the page knows which bets sent one, so the page can compare.
const SINCE = "quant.alerts.since", HELD = 70 * 60e3, SAME = 10 * 60e3; // a push waits an hour for a phone that's off; bets this close share an alert
const forget = () => { try { localStorage.removeItem(SINCE); } catch { /* private mode */ } };
export async function missedAlerts(D, now = Date.now()) {
  if (D.missing || !(await current().catch(() => null))) return 0;
  let since = NaN;
  try { since = Number(localStorage.getItem(SINCE) || NaN); if (!since) localStorage.setItem(SINCE, String(since = now)); } catch { return 0; }
  const got = (await caches.open("alerts").then((c) => c.match("got")).then((r) => r?.json()).catch(() => null)) || [];
  const front = new Set((D.shadow?.rules || []).filter((r) => r.status === "candidate" || r.status === "live").map((r) => r.id));
  const sent = [...new Set((cardPicks(D) || D.shadow?.picks || []).filter((p) => p.entry === "open" && !p.late && front.has(p.rule)).map((p) => Date.parse(p.posted_at)))]
    .filter((t) => t > since && t < now - HELD).sort((a, b) => b - a);
  let missed = 0, last = Infinity;
  for (const t of sent) {
    if (got.some((a) => a.came >= t - SAME && (a.tag === "test" || a.tag.startsWith(D.sport.id + "-") && Math.abs(Date.parse(a.tag.slice(D.sport.id.length + 1)) - t) < SAME))) break;
    if (last - t > SAME) missed++;
    last = t;
  }
  return missed;
}
// One can be a phone that was off for an hour. Two in a row is worth a look.
export async function alertNotice(D) {
  const n = await missedAlerts(D);
  return n < 2 ? null : h("p", { class: "note", role: "status" }, `The last ${n} ${D.sport.label} alerts never reached this phone. `, h("button", { type: "button", class: "btn", onclick: alertSetup, text: "Fix alerts" }));
}

let box = null;
export async function alertSetup() {
  if (box) return;
  const body = h("div", {}), before = document.activeElement;
  box = h("dialog", { class: "jump setup", "aria-labelledby": "setup-title" }, h("h2", { id: "setup-title", text: "Phone alerts" }), body,
    h("button", { type: "button", class: "btn", onclick: () => box.close(), text: "Close" }));
  box.addEventListener("click", (e) => { if (e.target === box) box.close(); });
  box.addEventListener("close", () => { box.remove(); box = null; before?.focus?.(); });
  document.body.append(box);
  box.showModal();

  const owner = /^([a-z0-9-]+)\.github\.io$/.exec(location.hostname)?.[1];
  const say = (text) => h("p", { text });
  const link = (s, path) => (owner ? h("a", { class: "btn", href: `https://github.com/${owner}/${s.repo}/${path}`, target: "_blank", rel: "noopener", text: s.label }) : h("span", { class: "btn", text: s.repo }));
  const what = "Get a message when a candidate rule makes a paper bet on an opening line. Setting it up needs this desk's GitHub account.";

  const begin = (label) => {
    const note = h("p", { class: "setup-note", role: "status" });
    const b = h("button", { type: "button", class: "btn go", text: label });
    b.addEventListener("click", async () => {
      b.disabled = true;
      note.textContent = "Making a code…";
      try { steps(await makeCode()); } catch (e) { note.textContent = e.message || "That didn't work. Try again."; b.disabled = false; }
    });
    return [h("div", { class: "setup-row" }, b), note];
  };
  function steps(code) {
    body.replaceChildren(say("This phone is ready. Now give GitHub the code, once for each desk:"), h("ol", {},
      h("li", {}, h("b", { text: "Copy the code." }), say("Keep it private: it lets its holder send alerts to this phone."), h("div", { class: "setup-row" }, copier("Copy code", code))),
      h("li", {}, h("b", { text: "Add it as a secret in both." }), say("Tap New repository secret, name it PHONE_ALERTS and paste the code. If it's already there, tap its pencil and paste over it."), h("div", { class: "setup-row" }, SPORTS.map((s) => link(s, "settings/secrets/actions")), copier("Copy name", "PHONE_ALERTS"))),
      h("li", {}, h("b", { text: "Send a test." }), say("Choose Run workflow and leave the box empty. It arrives in about a minute."), h("div", { class: "setup-row" }, SPORTS.map((s) => link(s, "actions/workflows/alerts.yml"))))),
    say("Finish before you close this. The code isn't kept, so starting over makes a new one."));
  }

  if (!can()) {
    body.replaceChildren(say(what), say(navigator.standalone === false ? "First add this site to your Home Screen: tap Share, then Add to Home Screen. Open it from there and come back to this page."
      : "This browser can't receive alerts. On an iPhone you need iOS 16.4 or later, and the app opened from your Home Screen."));
    return;
  }
  const sub = await current().catch(() => null);
  const last = await caches.open("alerts").then((c) => c.match("last")).then((r) => r?.json()).catch(() => null);
  if (!box) return;
  if (!sub) { body.replaceChildren(say(what), ...begin("Turn on alerts")); return; }
  const off = h("button", { type: "button", class: "btn", text: "Turn off" });
  off.addEventListener("click", async () => { await sub.unsubscribe(); body.replaceChildren(say("Alerts are off for this phone."), ...begin("Turn on alerts")); });
  const [row, note] = begin("Make a new code");
  row.append(off);
  const took = last?.wait >= 0 && (last.wait < 90 ? `${last.wait} seconds` : `${Math.round(last.wait / 60)} minutes`);
  body.replaceChildren(say("This phone can receive alerts." + (took ? ` The last one arrived ${took} after the desk checked its price.` : "")), say("If they stopped coming, make a new code and paste it over the old one in both desks. The old code stops working right away."), row, note);
}
