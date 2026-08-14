/* Noormap service worker — shell cache only (API always network). */
const CACHE_SHELL = "noormap-shell-v6";

const SHELL = [
  "/",
  "/print",
  "/static/css/styles.css",
  "/static/js/i18n.js",
  "/static/js/prefs.js",
  "/static/js/icons.js",
  "/static/js/layers.js",
  "/static/js/alerts.js",
  "/static/js/map.js",
  "/static/js/app.js",
  "/manifest.webmanifest",
  "/static/icons/icon.svg",
  "/static/icons/tips/smoke.svg",
  "/static/icons/tips/flood.svg",
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches
      .open(CACHE_SHELL)
      .then((cache) => cache.addAll(SHELL))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) =>
        Promise.all(keys.filter((k) => k !== CACHE_SHELL).map((k) => caches.delete(k)))
      )
      .then(() => self.clients.claim())
  );
});

async function cacheFirst(request) {
  const cached = await caches.match(request);
  if (cached) return cached;
  const fresh = await fetch(request);
  const cache = await caches.open(CACHE_SHELL);
  if (fresh && fresh.ok) cache.put(request, fresh.clone());
  return fresh;
}

self.addEventListener("fetch", (event) => {
  const { request } = event;
  if (request.method !== "GET") return;

  const url = new URL(request.url);

  // Never cache live data — avoids false "offline" on localhost
  if (url.origin === self.location.origin && url.pathname.startsWith("/api/")) {
    event.respondWith(fetch(request));
    return;
  }

  if (url.origin === self.location.origin) {
    if (
      url.pathname === "/" ||
      url.pathname === "/print" ||
      url.pathname.startsWith("/static/") ||
      url.pathname === "/sw.js" ||
      url.pathname === "/manifest.webmanifest"
    ) {
      event.respondWith(cacheFirst(request));
      return;
    }
  }

  if (
    url.hostname.includes("unpkg.com") ||
    url.hostname.includes("fonts.googleapis.com") ||
    url.hostname.includes("fonts.gstatic.com") ||
    url.hostname.includes("tile.openstreetmap.org")
  ) {
    event.respondWith(cacheFirst(request));
  }
});
