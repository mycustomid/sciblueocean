/* Blue Ocean web app (service worker v2).
   - Pages: network first (4 s), then the last copy, then /offline.html. Stored by path only, so a query string
     (booking reference, e-mail) is never written to the cache.
   - Hashed build files and fonts: cache first. Scripts, styles and photos: stale while revalidate, capped.
   - /api/, /studio/ and every non-GET or Range request are left to the network untouched. */
const VERSION = 'v2';
const PAGES = 'bo-pages-' + VERSION;
const ASSETS = 'bo-assets-' + VERSION;
const IMAGES = 'bo-img-' + VERSION;
const OFFLINE = '/offline.html';
const SHELL = [OFFLINE, '/pwa/icon-192.png', '/experience/', '/experience/search/'];
const LIMIT = { [PAGES]: 40, [ASSETS]: 120, [IMAGES]: 160 };
const PAGE_WAIT_MS = 4000;

self.addEventListener('install', (event) => {
  event.waitUntil(
    caches.open(PAGES)
      .then((cache) => Promise.allSettled(SHELL.map((path) => cache.add(path))))
      .then(() => self.skipWaiting()),
  );
});

self.addEventListener('activate', (event) => {
  const keep = new Set([PAGES, ASSETS, IMAGES]);
  event.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((key) => !keep.has(key)).map((key) => caches.delete(key))))
      .then(() => (self.registration.navigationPreload ? self.registration.navigationPreload.enable() : undefined))
      .then(() => self.clients.claim()),
  );
});

async function trim(name) {
  const cache = await caches.open(name);
  const keys = await cache.keys();
  const extra = keys.length - LIMIT[name];
  if (extra > 0) { await Promise.all(keys.slice(0, extra).map((key) => cache.delete(key))); }
}

async function store(name, request, response) {
  const cache = await caches.open(name);
  await cache.put(request, response);
  await trim(name);
}

function pageKey(url) { return new Request(url.origin + url.pathname); }

async function page(event) {
  const url = new URL(event.request.url);
  const key = pageKey(url);
  const network = (async () => {
    const response = (await event.preloadResponse) || (await fetch(event.request));
    if (response.ok && !response.redirected && url.pathname.startsWith('/experience/')) {
      event.waitUntil(store(PAGES, key, response.clone()));
    }
    return response;
  })();
  network.catch(() => {});
  try {
    return await Promise.race([network, new Promise((_, reject) => setTimeout(reject, PAGE_WAIT_MS))]);
  } catch {
    const hit = await caches.match(key, { cacheName: PAGES });
    if (hit) { return hit; }
    try { return await network; } catch { return (await caches.match(OFFLINE)) || Response.error(); }
  }
}

async function cacheFirst(event, name) {
  const hit = await caches.match(event.request, { cacheName: name });
  if (hit) { return hit; }
  const response = await fetch(event.request);
  if (response.ok) { event.waitUntil(store(name, event.request, response.clone())); }
  return response;
}

async function staleWhileRevalidate(event, name) {
  const hit = await caches.match(event.request, { cacheName: name });
  const fresh = fetch(event.request).then((response) => {
    if (response.ok) { event.waitUntil(store(name, event.request, response.clone())); }
    return response;
  });
  fresh.catch(() => {});
  return hit || fresh;
}

self.addEventListener('fetch', (event) => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== location.origin || request.headers.has('range')) { return; }
  if (url.pathname.startsWith('/api/') || url.pathname.startsWith('/studio/')) { return; }
  if (request.mode === 'navigate') { event.respondWith(page(event)); return; }
  if (url.pathname.startsWith('/_astro/') || /\.woff2?$/.test(url.pathname)) { event.respondWith(cacheFirst(event, ASSETS)); return; }
  if (/\.(?:css|js)$/.test(url.pathname)) { event.respondWith(staleWhileRevalidate(event, ASSETS)); return; }
  if (/\.(?:webp|png|jpe?g|svg|avif)$/.test(url.pathname)) { event.respondWith(staleWhileRevalidate(event, IMAGES)); }
});
