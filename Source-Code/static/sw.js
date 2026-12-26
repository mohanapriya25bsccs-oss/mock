/* BirdBuddy service worker — app shell precache + network-first HTML.
 *
 * Strategy:
 *   - App shell (HTML fallback, CSS, JS, icons, bird portraits, manifest):
 *     precached on install for instant offline startup.
 *   - HTML page navigations: network-first so content is fresh, with cached page
 *     fallback and a dedicated /offline page when nothing is cached.
 *   - Dynamic data (/api/, /export*): always network, never cached.
 */
const CACHE_NAME = "birdbuddy-v12";
const ROOT = self.registration.scope;
const OFFLINE_URL = ROOT + "offline";

const PRECACHE = [
  ROOT,
  ROOT + "splash",
  ROOT + "identify",
  ROOT + "life-list",
  ROOT + "migration",
  ROOT + "map",
  ROOT + "profile",
  ROOT + "dashboard",
  ROOT + "register",
  ROOT + "login",
  OFFLINE_URL,
  ROOT + "manifest.json",
  ROOT + "static/img/icon.svg",
  ROOT + "static/img/icon-192.png",
  ROOT + "static/img/icon-512.png",
  ROOT + "static/img/icon-maskable-192.png",
  ROOT + "static/img/icon-maskable-512.png",
  ROOT + "static/img/apple-touch-icon.png",
  ROOT + "static/img/bird-placeholder.svg",
  ROOT + "static/img/birds/hero-garden.svg",
  ROOT + "static/img/birds/american-robin.svg",
  ROOT + "static/img/birds/northern-cardinal.svg",
  ROOT + "static/img/birds/blue-jay.svg",
  ROOT + "static/img/birds/black-capped-chickadee.svg",
  ROOT + "static/img/birds/house-sparrow.svg",
  ROOT + "static/img/birds/mourning-dove.svg",
  ROOT + "static/img/birds/american-goldfinch.svg",
  ROOT + "static/img/birds/downy-woodpecker.svg",
  ROOT + "static/img/birds/european-starling.svg",
  ROOT + "static/img/birds/carolina-wren.svg",
  ROOT + "static/img/birds/ruby-throated-hummingbird.svg",
  ROOT + "static/img/birds/american-crow.svg",
  ROOT + "static/css/tokens.css",
  ROOT + "static/css/base.css",
  ROOT + "static/css/layout.css",
  ROOT + "static/css/components.css",
  ROOT + "static/css/pages.css",
  ROOT + "static/css/splash.css",
  ROOT + "static/css/landing.css",
  ROOT + "static/css/mobile-pages.css",
  ROOT + "static/css/dashboard.css",
  ROOT + "static/css/auth.css",
  ROOT + "static/css/profile.css",
  ROOT + "static/css/identify.css",
  ROOT + "static/css/features.css",
  ROOT + "static/js/auth.js",
  ROOT + "static/js/app.js",
  ROOT + "static/js/splash.js",
  ROOT + "static/js/identify.js",
  ROOT + "static/js/guide.js",
  ROOT + "static/js/map.js",
  ROOT + "static/js/sightings.js",
  ROOT + "static/js/form.js",
];

function cacheable(response) {
  return response && response.ok && (response.type === "basic" || response.type === "default");
}

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => cache.addAll(PRECACHE))
      .then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((key) => key !== CACHE_NAME).map((key) => caches.delete(key))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") self.skipWaiting();
});

self.addEventListener("fetch", (event) => {
  const request = event.request;
  if (request.method !== "GET") return;

  const url = new URL(request.url);
  if (url.origin !== self.location.origin) return;
  if (url.pathname.startsWith("/api/") || url.pathname.startsWith("/export")) return;

  if (request.mode === "navigate") {
    event.respondWith(
      fetch(request)
        .then((response) => {
          if (cacheable(response)) {
            const copy = response.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(request, copy)).catch(() => {});
          }
          return response;
        })
        .catch(async () => {
          const cache = await caches.open(CACHE_NAME);
          return (
            (await cache.match(request, { ignoreSearch: true })) ||
            (await cache.match(ROOT)) ||
            (await cache.match(OFFLINE_URL)) ||
            new Response("BirdBuddy is offline. Reconnect to load this page.", {
              status: 503,
              headers: { "Content-Type": "text/plain; charset=utf-8" },
            })
          );
        })
    );
    return;
  }

  event.respondWith(
    caches.match(request).then((hit) => {
      if (hit) return hit;
      return fetch(request).then((response) => {
        if (cacheable(response)) {
          const copy = response.clone();
          caches.open(CACHE_NAME).then((cache) => cache.put(request, copy)).catch(() => {});
        }
        return response;
      });
    })
  );
});

