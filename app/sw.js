/* Service worker · Seguimiento de Autobuses (FIMOVIT)
   - Guarda la "cáscara" de la app (HTML, íconos, Leaflet, fuentes) para que abra rápido y sin conexión.
   - NUNCA guarda posiciones de autobuses (/api/*.json, avl.xml) ni teselas del mapa.
   - Al publicar una versión nueva, cambie VERSION para que los teléfonos la actualicen. */
const VERSION = "bus-v1";
const SHELL = [
  "./", "./index.html", "./manifest.webmanifest",
  "./icons/icon-192.png", "./icons/icon-512.png", "./icons/apple-touch-icon.png", "./icons/favicon-32.png",
  "./lib/leaflet.js", "./lib/leaflet.css", "./icons/icon-maskable-192.png", "./icons/icon-maskable-512.png"
];
self.addEventListener("install", e => {
  e.waitUntil(caches.open(VERSION).then(c => Promise.all(SHELL.map(u => c.add(u).catch(() => null)))).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== VERSION).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
const noCache = url => url.pathname.includes("/api/") || url.pathname.endsWith("avl.xml") ||
  /arcgisonline\.com|cartocdn\.com|tile\.openstreetmap\.org/.test(url.hostname);
self.addEventListener("fetch", e => {
  const req = e.request; if (req.method !== "GET") return;
  const url = new URL(req.url);
  if (noCache(url)) return;                                   // datos en vivo y mapa: siempre de la red
  if (req.mode === "navigate") {                              // la app: red primero, copia guardada si no hay conexión
    e.respondWith(fetch(req).then(r => { const c = r.clone(); caches.open(VERSION).then(k => k.put("./index.html", c)); return r; })
      .catch(() => caches.match("./index.html")));
    return;
  }
  e.respondWith(caches.match(req).then(hit => {               // resto: copia guardada y se actualiza en segundo plano
    const net = fetch(req).then(r => { if (r.ok || r.type === "opaque") { const c = r.clone(); caches.open(VERSION).then(k => k.put(req, c)); } return r; }).catch(() => hit);
    return hit || net;
  }));
});
