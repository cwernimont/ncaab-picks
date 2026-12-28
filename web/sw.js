// Shows the desk's alerts on a phone and opens the right page when one is tapped (js/alerts.js sets it up,
// quant/betting/alerts.py sends). It keeps no copy of the site, so pages always load fresh.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));

// Every push must show something: phones cancel a site's alerts after a few silent ones.
self.addEventListener("push", (e) => {
  let m = {};
  try { m = e.data.json(); } catch { /* shown as a plain "something happened" below */ }
  const since = (t) => Math.max(0, Math.round((Date.now() - Date.parse(t)) / 1000)); // NaN without a time
  const ago = (s) => { const n = s < 90 ? s : Math.round(s / 60); return `${n} ${s < 90 ? "second" : "minute"}${n === 1 ? "" : "s"} ago`; };
  // A bet can come long after its price was first seen (`at`). The desk checks the price again as it bets (`stood`).
  const age = since(m.at), wait = since(m.stood ?? m.at);
  const seen = age >= 0 ? ` Price seen ${ago(age)}${wait >= 600 ? ", so it may be gone." : age >= 600 ? `, still there ${ago(wait)}. Check it now.` : ". Check it now."}` : "";
  // The phone remembers what arrived and how long the last one took, so the page can tell when alerts stop (js/alerts.js).
  e.waitUntil(caches.open("alerts").then(async (c) => {
    if (wait >= 0) await c.put("last", new Response(JSON.stringify({ wait })));
    const got = await c.match("got").then((r) => r?.json()).catch(() => null) || [];
    await c.put("got", new Response(JSON.stringify([...got, { tag: String(m.tag || ""), came: Date.now() }].slice(-60))));
  }).catch(() => {}));
  e.waitUntil(self.registration.showNotification(m.title || "The Quant", {
    body: (m.body || "Something new on the desk.") + seen, tag: m.tag, icon: "icons/icon-192.png", data: { url: m.url || "#today" },
  }));
});

self.addEventListener("notificationclick", (e) => {
  e.notification.close();
  const url = String(e.notification.data?.url || "#today"), hash = url.startsWith("#") ? url : "#today";
  e.waitUntil((async () => {
    const open = await self.clients.matchAll({ type: "window", includeUncontrolled: true });
    const page = open.find((c) => c.url.startsWith(self.registration.scope));
    if (!page) return self.clients.openWindow(self.registration.scope + hash);
    page.postMessage({ open: hash });
    return page.focus();
  })());
});
