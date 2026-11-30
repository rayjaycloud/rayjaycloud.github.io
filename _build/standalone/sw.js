/* BUSTA BEAT service worker: keeps every file of the app on the phone, so it opens and runs with no connection.
   Files are served from the phone first. When there is a connection, a newer version is fetched in the background
   and used the next time the app opens. VERSION and FILES are filled in by build_standalone.py. */
const VERSION = '__VERSION__';
const FILES = __FILES__;
const CACHE = 'busta-beat-' + VERSION;

self.addEventListener('install', (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES.map((f) => new Request(f, { cache: 'reload' })))).then(() => self.skipWaiting()));
});
self.addEventListener('activate', (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k.startsWith('busta-beat-') && k !== CACHE).map((k) => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener('fetch', (e) => {
  const req = e.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;
  /* the app is one page: any address inside it opens index.html */
  const key = req.mode === 'navigate' ? new URL('index.html', self.registration.scope).href : req.url;
  e.respondWith(caches.open(CACHE).then((c) => c.match(key, { ignoreSearch: true }).then((hit) => hit || fetch(req).then((r) => {
    if (r && r.ok && r.type === 'basic') c.put(key, r.clone());
    return r;
  }))).catch(() => caches.match(key, { ignoreSearch: true }).then((hit) => hit || Response.error())));
});
