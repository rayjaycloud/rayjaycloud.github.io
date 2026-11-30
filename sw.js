/* BUSTA BEAT service worker: keeps every file of the app on the phone, so it opens and runs with no connection.
   Files are served from the phone first. When there is a connection, a newer version is fetched in the background
   and used the next time the app opens. VERSION and FILES are filled in by build_standalone.py. */
const VERSION = '64af3ed0ae34';
const FILES = ["./", "bb-local.js", "index.html", "manifest.webmanifest", "fonts/barlow-condensed-latin-500-normal.woff2", "fonts/barlow-condensed-latin-600-normal.woff2", "fonts/barlow-condensed-latin-700-normal.woff2", "fonts/fonts.css", "fonts/inter-latin-400-normal.woff2", "fonts/inter-latin-500-normal.woff2", "fonts/inter-latin-600-normal.woff2", "fonts/michroma-latin-400-normal.woff2", "fonts/permanent-marker-latin-400-normal.woff2", "fonts/silkscreen-latin-400-normal.woff2", "fonts/silkscreen-latin-700-normal.woff2", "fonts/vt323-latin-400-normal.woff2", "icons/favicon-32.png", "icons/icon-192.png", "icons/icon-512.png", "icons/icon-maskable-512.png"];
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
