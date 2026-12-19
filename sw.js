// Offline support: network first so weekly updates show, cached copy when offline.
// Pages and scripts skip the browser's own cache so a new version shows on the next open.
const C = 'screen-weekly-v29';
const SHELL = ['./', 'index.html', 'manifest.webmanifest', 'firebase-config.js', 'tmdb-config.js', 'cloud.js', 'zh-chars.js', 'icons/icon-192.png', 'icons/icon-512.png', 'icons/apple-touch-icon.png', 'icons/sw-light.png'];
self.addEventListener('install', e => { e.waitUntil(caches.open(C).then(c => c.addAll(SHELL)).then(() => self.skipWaiting())); });
self.addEventListener('activate', e => { e.waitUntil(caches.keys().then(ks => Promise.all(ks.filter(k => k !== C).map(k => caches.delete(k)))).then(() => self.clients.claim())); });
self.addEventListener('fetch', e => {
  const r = e.request;
  if (r.method !== 'GET' || new URL(r.url).origin !== location.origin) return;
  const u = new URL(r.url), fresh = r.mode === 'navigate' || /\.(html|js|webmanifest)$/.test(u.pathname) || u.pathname.endsWith('/');
  e.respondWith((fresh ? fetch(r.url, { cache: 'no-cache' }) : fetch(r)).then(res => { const copy = res.clone(); caches.open(C).then(c => c.put(r, copy)); return res; })
    .catch(() => caches.match(r).then(m => m || caches.match('index.html'))));
});
