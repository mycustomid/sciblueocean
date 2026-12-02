/* Blue Ocean web app: pages and assets come from the network first, the cache only
   steps in when the phone is offline. API calls and anything that is not a GET are never cached. */
const CACHE = 'bo-app-v1';
const OFFLINE = '/offline.html';
self.addEventListener('install', event => {
  event.waitUntil(caches.open(CACHE).then(cache => cache.addAll([OFFLINE, '/pwa/icon-192.png'])).then(() => self.skipWaiting()));
});
self.addEventListener('activate', event => {
  event.waitUntil(caches.keys().then(keys => Promise.all(keys.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', event => {
  const request = event.request;
  const url = new URL(request.url);
  if (request.method !== 'GET' || url.origin !== location.origin || url.pathname.startsWith('/api/')) { return; }
  event.respondWith(fetch(request).then(response => {
    if (response.ok && (request.mode === 'navigate' || /\.(css|js|webp|png|svg|woff2?)$/.test(url.pathname)) && !url.pathname.startsWith('/studio/')) {
      const copy = response.clone();
      caches.open(CACHE).then(cache => cache.put(request, copy));
    }
    return response;
  }).catch(() => caches.match(request).then(hit => hit || (request.mode === 'navigate' ? caches.match(OFFLINE) : Response.error()))));
});
