/* BUSTA BEAT, installed build: storage on this phone.
   The app is written against claude.ai's page runtime (claude.use('db' | 'user' | 'assets' | 'downloads')).
   Installed outside claude.ai there is no such runtime, so this file answers the same calls from IndexedDB on the
   phone: documents by path, uploaded audio as blobs, and downloads as ordinary browser downloads. Only the parts
   of the runtime the app uses are here. It also registers the service worker that keeps the app working offline. */
(function () {
  'use strict';
  window.BB_STANDALONE = true;

  const DB_NAME = 'busta-beat', DOCS = 'docs', BLOBS = 'blobs';
  let dbp = null;
  function open() {
    if (dbp) return dbp;
    dbp = new Promise((ok, no) => {
      let r;
      try { r = indexedDB.open(DB_NAME, 1); } catch (e) { no(e); return; }
      r.onupgradeneeded = () => {
        const d = r.result;
        if (!d.objectStoreNames.contains(DOCS)) d.createObjectStore(DOCS, { keyPath: 'path' }).createIndex('parent', 'parent');
        if (!d.objectStoreNames.contains(BLOBS)) d.createObjectStore(BLOBS);
      };
      r.onsuccess = () => { const d = r.result; d.onversionchange = () => { try { d.close(); } catch (e) {} dbp = null; }; ok(d); };
      r.onerror = () => no(r.error);
      r.onblocked = () => no(new Error('blocked'));
    });
    dbp.catch(() => { dbp = null; });
    return dbp;
  }
  const quota = (e) => (e && (e.name === 'QuotaExceededError' || (e.inner && e.inner.name === 'QuotaExceededError')) ? Object.assign(new Error('Storage is full'), { code: 'quota_exceeded' }) : e);
  function tx(store, mode, fn) {
    return open().then((d) => new Promise((ok, no) => {
      const t = d.transaction(store, mode), st = t.objectStore(store);
      let out;
      try { out = fn(st); } catch (e) { no(quota(e)); return; }
      t.oncomplete = () => ok(out && 'result' in out ? out.result : out);
      t.onerror = () => no(quota(t.error));
      t.onabort = () => no(quota(t.error || new Error('aborted')));
    }));
  }
  const newId = () => {
    const a = new Uint8Array(15), c = 'ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789';
    crypto.getRandomValues(a);
    return Array.from(a, (x) => c[x % 62]).join('').slice(0, 20);
  };
  const copy = (v) => (v == null ? v : typeof structuredClone === 'function' ? structuredClone(v) : JSON.parse(JSON.stringify(v)));
  const clean = (p) => String(p).replace(/^\/+|\/+$/g, '');

  /* change listeners, in this window and in other windows of the app */
  const subs = new Set();
  let chan = null;
  try { chan = new BroadcastChannel('busta-beat-db'); chan.onmessage = (e) => notify(e.data, true); } catch (e) { chan = null; }
  function notify(path, remote) {
    subs.forEach((s) => { if (s.match(path)) s.run(); });
    if (!remote && chan) try { chan.postMessage(path); } catch (e) {}
  }
  const parentOf = (path) => path.slice(0, path.lastIndexOf('/'));

  function docSnap(path, rec) {
    const data = rec ? rec.data : undefined;
    return { id: path.slice(path.lastIndexOf('/') + 1), exists: !!rec, data: () => copy(data), metadata: { fromCache: false, hasPendingWrites: false } };
  }
  function DocRef(path) {
    path = clean(path);
    const ref = {
      id: path.slice(path.lastIndexOf('/') + 1),
      path,
      collection: (name) => ColRef(path + '/' + clean(name)),
      get: () => tx(DOCS, 'readonly', (st) => st.get(path)).then((rec) => docSnap(path, rec)),
      set: (data) => {
        let body;
        try { body = copy(data); } catch (e) { return Promise.reject(e); }
        return tx(DOCS, 'readwrite', (st) => st.put({ path, parent: parentOf(path), data: body })).then(() => { notify(path); });
      },
      delete: () => tx(DOCS, 'readwrite', (st) => st.delete(path)).then(() => { notify(path); }),
      onSnapshot: (cb, err) => {
        let live = true, n = 0;
        const run = () => { const k = ++n; ref.get().then((s) => { if (live && k === n) cb(s); }, (e) => { if (live && err) err(e); }); };
        const sub = { match: (p) => p === path, run };
        subs.add(sub); run();
        return () => { live = false; subs.delete(sub); };
      }
    };
    return ref;
  }
  function Query(path, order) {
    const q = {
      orderBy: (field, dir) => Query(path, { field, desc: dir === 'desc' }),
      get: () => tx(DOCS, 'readonly', (st) => st.index('parent').getAll(path)).then((rows) => {
        rows = rows || [];
        if (order) {
          const f = order.field, s = order.desc ? -1 : 1, v = (r) => (r.data && r.data[f] != null ? r.data[f] : -Infinity);
          rows.sort((a, b) => (v(a) < v(b) ? -s : v(a) > v(b) ? s : 0));
        }
        const docs = rows.map((r) => docSnap(r.path, r));
        return { docs, size: docs.length, empty: !docs.length, metadata: { fromCache: false, hasPendingWrites: false } };
      }),
      onSnapshot: (cb, err) => {
        let live = true, n = 0;
        const run = () => { const k = ++n; q.get().then((s) => { if (live && k === n) cb(s); }, (e) => { if (live && err) err(e); }); };
        const sub = { match: (p) => parentOf(p) === path, run };
        subs.add(sub); run();
        return () => { live = false; subs.delete(sub); };
      }
    };
    return q;
  }
  function ColRef(path) {
    path = clean(path);
    return Object.assign(Query(path, null), { path, doc: (id) => DocRef(path + '/' + (id ? clean(id) : newId())) });
  }

  const db = { doc: (p) => DocRef(p), collection: (p) => ColRef(p) };
  const user = { id: () => Promise.resolve('phone') };
  const assets = {
    upload: (blob, opts) => {
      const id = 'a-' + newId();
      const b = blob instanceof Blob ? blob : new Blob([blob], { type: (opts && opts.type) || '' });
      return tx(BLOBS, 'readwrite', (st) => st.put(b, id)).then(() => ({ id, url: '/_blob/' + id, type: b.type, size: b.size }));
    },
    delete: (id) => tx(BLOBS, 'readwrite', (st) => st.delete(String(id))).then(() => undefined)
  };
  /* a stored blob, read back as a fetch Response, as the app reads /_blob/ urls on claude.ai */
  const res = (id) => tx(BLOBS, 'readonly', (st) => st.get(String(id))).then(
    (b) => (b ? new Response(b, { status: 200, headers: { 'Content-Type': b.type || 'application/octet-stream' } }) : new Response(null, { status: 404 })),
    () => new Response(null, { status: 503 })
  );
  const downloads = {
    save: ({ filename, data }) => new Promise((ok, no) => {
      try {
        const blob = data instanceof Blob ? data : new Blob([data]);
        if (!blob.size) { no(Object.assign(new Error('empty'), { code: 'bad_request' })); return; }
        const url = URL.createObjectURL(blob), a = document.createElement('a');
        a.href = url; a.download = String(filename || 'busta-beat-file').slice(0, 200); a.rel = 'noopener';
        document.body.appendChild(a); a.click(); a.remove();
        setTimeout(() => URL.revokeObjectURL(url), 60000);
        ok({ status: 'saved' });
      } catch (e) { no(Object.assign(new Error('Couldn’t save'), { code: 'unavailable' })); }
    })
  };

  /* resolve like claude.ai does: after the page script's first run, and null where storage is missing */
  const caps = { db, user, assets, downloads };
  const ready = open().then(() => true, () => false);
  window.claude = Object.freeze({
    use: (name) => ready.then((ok) => (ok || name === 'downloads' ? caps[name] || null : null))
  });
  window.BBLocal = { res };

  /* keep songs from being cleared when the phone runs low on space */
  try { if (navigator.storage && navigator.storage.persist) navigator.storage.persisted().then((p) => { if (!p) navigator.storage.persist(); }); } catch (e) {}

  /* the service worker keeps every file of the app on the phone, so it opens with no connection */
  if ('serviceWorker' in navigator && location.protocol !== 'file:') {
    const sw = navigator.serviceWorker, hadOne = !!sw.controller;
    window.addEventListener('load', () => {
      sw.register('sw.js').then((reg) => {
        /* an installed app on a phone is usually resumed, not reopened, so look for a new version whenever it comes
           back to the screen (the browser only looks by itself when the page loads) */
        document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'visible') reg.update().catch(() => {}); });
      }).catch(() => {});
    });
    /* a new version has taken over: offer to reload into it instead of waiting for the next time the app opens */
    sw.addEventListener('controllerchange', () => {
      if (!hadOne || document.getElementById('bbUpdate')) return;
      const bar = document.createElement('div'), msg = document.createElement('span'), go = document.createElement('button'), later = document.createElement('button');
      bar.id = 'bbUpdate'; bar.setAttribute('role', 'status');
      bar.style.cssText = 'position:fixed;left:10px;right:10px;top:10px;margin:0 auto;max-width:560px;z-index:9999;display:flex;align-items:center;gap:10px;padding:10px 12px 10px 16px;border-radius:10px;background:#16181B;color:#F1EEE6;border:1px solid #000;box-shadow:0 8px 20px rgba(0,0,0,.6),inset 0 1px 0 rgba(255,255,255,.08);font:600 15px/1.25 "Barlow Condensed",sans-serif;letter-spacing:.03em';
      msg.style.cssText = 'flex:1 1 auto;min-width:0';
      msg.textContent = 'A new version of BUSTA BEAT is ready. Save your song first, then reload.';
      const key = (b, bg, fg) => { b.type = 'button'; b.style.cssText = 'flex:none;height:40px;padding:0 14px;border-radius:7px;border:1px solid rgba(0,0,0,.6);background:' + bg + ';color:' + fg + ';font:inherit;text-transform:uppercase;cursor:pointer'; };
      key(go, '#FF8A3D', '#1E0C02'); go.textContent = 'Reload'; go.addEventListener('click', () => location.reload());
      key(later, '#3C3D42', '#ECE7DC'); later.textContent = 'Later'; later.addEventListener('click', () => bar.remove());
      bar.append(msg, go, later); document.body.append(bar);
    });
  }
})();
