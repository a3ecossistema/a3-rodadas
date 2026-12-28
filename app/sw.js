/* A3 · service worker
   - guarda o app para abrir offline
   - atualiza data.json em segundo plano (periodic sync / sync / mensagem da página)
   - notifica quando aparece publicação nova e a permissão já foi dada
*/
const SHELL = 'a3-shell-v4';
const DATA  = 'a3-data-v1';
const META  = 'a3-meta-v1';
const SHELL_FILES = [
  './',
  './index.html',
  './painel.html',
  './estado.html',
  './manifest.webmanifest',
  './icon-192.png',
  './icon-512.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(SHELL);
    await cache.addAll(SHELL_FILES);
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keep = [SHELL, DATA, META];
    const names = await caches.keys();
    await Promise.all(names.filter(n => !keep.includes(n)).map(n => caches.delete(n)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);

  // só cuida do próprio app
  if (url.origin !== self.location.origin) return;

  if (req.mode === 'navigate') {
    event.respondWith((async () => {
      try {
        const fresh = await fetch(req);
        const cache = await caches.open(SHELL);
        cache.put('./index.html', fresh.clone());
        return fresh;
      } catch (e) {
        const cache = await caches.open(SHELL);
        return (await cache.match('./index.html')) || (await cache.match('./')) || Response.error();
      }
    })());
    return;
  }

  if (url.pathname.endsWith('/data.json') || url.pathname.endsWith('/estado.json')) {
    event.respondWith((async () => {
      try {
        const fresh = await fetch(req, { cache: 'no-store' });
        const cache = await caches.open(DATA);
        cache.put(url.pathname, fresh.clone());
        return fresh;
      } catch (e) {
        const cache = await caches.open(DATA);
        return (await cache.match(url.pathname)) || Response.error();
      }
    })());
    return;
  }

  event.respondWith((async () => {
    const cache = await caches.open(SHELL);
    const hit = await cache.match(req);
    if (hit) return hit;
    try {
      const fresh = await fetch(req);
      if (fresh.ok) cache.put(req, fresh.clone());
      return fresh;
    } catch (e) {
      return Response.error();
    }
  })());
});

async function atualizar() {
  const res = await fetch('./data.json?t=' + Date.now(), { cache: 'no-store' });
  if (!res.ok) throw new Error('data.json HTTP ' + res.status);
  const texto = await res.text();
  const dados = JSON.parse(texto);

  const dataCache = await caches.open(DATA);
  await dataCache.put('./data.json', new Response(texto, {
    headers: { 'Content-Type': 'application/json' }
  }));

  const metaCache = await caches.open(META);
  const anteriorRes = await metaCache.match('./last');
  let anteriorId = null;
  if (anteriorRes) {
    try { anteriorId = (await anteriorRes.json()).id; } catch (e) {}
  }

  const primeiro = (dados.posts && dados.posts[0]) || null;
  const novo = !!(anteriorId && primeiro && primeiro.id !== anteriorId);

  await metaCache.put('./last', new Response(JSON.stringify({
    id: primeiro ? primeiro.id : null,
    at: Date.now()
  }), { headers: { 'Content-Type': 'application/json' } }));

  if (novo) {
    try {
      await self.registration.showNotification('A3 · publicação nova', {
        body: primeiro.title,
        icon: './icon-192.png',
        badge: './icon-192.png',
        tag: 'a3-publicacao',
        data: { url: primeiro.link || './' }
      });
    } catch (e) {
      // sem permissão ou plataforma sem suporte: segue sem notificar
    }
  }

  const clientes = await self.clients.matchAll({ includeUncontrolled: true, type: 'window' });
  clientes.forEach(function (c) {
    c.postMessage({ type: 'REFRESHED', at: Date.now(), count: (dados.posts || []).length, novo: novo });
  });

  return { count: (dados.posts || []).length, novo: novo };
}

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'CHECK_NOW') {
    event.waitUntil(atualizar().catch(function () {}));
  }
});

self.addEventListener('periodicsync', (event) => {
  if (event.tag === 'a3-refresh') {
    event.waitUntil(atualizar().catch(function () {}));
  }
});

self.addEventListener('sync', (event) => {
  if (event.tag === 'a3-refresh-once') {
    event.waitUntil(atualizar().catch(function () {}));
  }
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const destino = (event.notification.data && event.notification.data.url) || './';
  event.waitUntil((async () => {
    const clientes = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (const c of clientes) {
      if ('focus' in c) { c.navigate(destino); return c.focus(); }
    }
    if (self.clients.openWindow) return self.clients.openWindow(destino);
  })());
});
