// Shows the desk's alerts on a phone and opens the right page when one is tapped (js/alerts.js sets it up,
// quant/betting/alerts.py sends). It keeps no copy of the site, so pages always load fresh.
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", (e) => e.waitUntil(self.clients.claim()));

// Every push must show something: phones cancel a site's alerts after a few silent ones.
self.addEventListener("push", (e) => {
  let m = {};
  try { m = e.data.json(); } catch { /* shown as a plain "something happened" below */ }
  e.waitUntil(self.registration.showNotification(m.title || "The Quant", {
    body: m.body || "Something new on the desk.", tag: m.tag, icon: "icons/icon-192.png", data: { url: m.url || "#today" },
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
