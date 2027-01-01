/* A3 · service worker
   - guarda o app inteiro para abrir offline (todas as páginas de app/)
   - atualiza data.json em segundo plano (periodic sync / sync / mensagem da página)
   - mostra notificação quando chega push do servidor de push (evento push)
   - notifica também quando o próprio app vê publicação nova (modo sem servidor)
*/
const VERSAO = 'a3-v16';
const SHELL = VERSAO + '-shell';
const DATA  = 'a3-data-v1';
const META  = 'a3-meta-v1';

// tudo que o app precisa para abrir sem rede
const SHELL_FILES = [
  './',
  './index.html',
  './painel.html',
  './console.html',
  './estado.html',
  './tempos.html',
  './fila.html',
  './galeria.html',
  './peca.html',
  './pedido.html',
  './pedidos.html',
  './push.html',
  './producao.html',
  './falhas.html',
  './manutencao.html',
  './consistencia.html',
  './busca.html',
  './guias.html',
  './como-funciona.html',
  './espera.html',
  './fechamento.html',
  './fila-propostas.html',
  './proposta.html',
  './qualidade.html',
  './instagram.html',
  './blog.html',
  './busca.json',
  './manifest.webmanifest',
  './icon-192.png',
  './icon-512.png',
  './icon-512-maskable.png'
];

self.addEventListener('install', (event) => {
  event.waitUntil((async () => {
    const cache = await caches.open(SHELL);
    // addAll falha inteiro se um arquivo faltar: guarda um por um e segue
    await Promise.all(SHELL_FILES.map((u) => cache.add(u).catch(() => {})));
    await self.skipWaiting();
  })());
});

self.addEventListener('activate', (event) => {
  event.waitUntil((async () => {
    const keep = [SHELL, DATA, META];
    const names = await caches.keys();
    await Promise.all(names.filter((n) => !keep.includes(n)).map((n) => caches.delete(n)));
    await self.clients.claim();
  })());
});

self.addEventListener('fetch', (event) => {
  const req = event.request;
  if (req.method !== 'GET') return;
  const url = new URL(req.url);
  if (url.origin !== self.location.origin) return;

  // navegação: rede primeiro, cache da própria página depois, index por último
  if (req.mode === 'navigate') {
    event.respondWith((async () => {
      const cache = await caches.open(SHELL);
      try {
        const fresh = await fetch(req);
        if (fresh.ok) cache.put(req, fresh.clone());
        return fresh;
      } catch (e) {
        const proprio = await cache.match(req, { ignoreSearch: true });
        if (proprio) return proprio;
        const nome = url.pathname.split('/').pop() || 'index.html';
        return (await cache.match('./' + nome, { ignoreSearch: true })) ||
               (await cache.match('./index.html')) || Response.error();
      }
    })());
    return;
  }

  // dados: rede primeiro, cache depois
  if (/\.json$/.test(url.pathname)) {
    event.respondWith((async () => {
      const cache = await caches.open(DATA);
      try {
        const fresh = await fetch(req, { cache: 'no-store' });
        if (fresh.ok) cache.put(url.pathname, fresh.clone());
        return fresh;
      } catch (e) {
        return (await cache.match(url.pathname)) || Response.error();
      }
    })());
    return;
  }

  // estáticos: cache primeiro
  event.respondWith((async () => {
    const cache = await caches.open(SHELL);
    const hit = await cache.match(req, { ignoreSearch: true });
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
  await dataCache.put('./data.json', new Response(texto, { headers: { 'Content-Type': 'application/json' } }));

  const metaCache = await caches.open(META);
  const anteriorRes = await metaCache.match('./last');
  let anteriorId = null;
  if (anteriorRes) { try { anteriorId = (await anteriorRes.json()).id; } catch (e) {} }

  const primeiro = (dados.posts && dados.posts[0]) || null;
  const novo = !!(anteriorId && primeiro && primeiro.id !== anteriorId);

  await metaCache.put('./last', new Response(JSON.stringify({ id: primeiro ? primeiro.id : null, at: Date.now() }),
    { headers: { 'Content-Type': 'application/json' } }));

  if (novo) {
    try {
      await self.registration.showNotification('A3 · publicação nova', {
        body: primeiro.title, icon: './icon-192.png', badge: './icon-192.png',
        tag: 'a3-publicacao', data: { url: primeiro.link || './' }
      });
    } catch (e) {}
  }

  const clientes = await self.clients.matchAll({ includeUncontrolled: true, type: 'window' });
  clientes.forEach(function (c) {
    c.postMessage({ type: 'REFRESHED', at: Date.now(), count: (dados.posts || []).length, novo: novo });
  });
  return { count: (dados.posts || []).length, novo: novo };
}

// push vindo de um servidor de push (quando existir); o app funciona sem ele
self.addEventListener('push', (event) => {
  let dados = {};
  try { dados = event.data ? event.data.json() : {}; } catch (e) { dados = { body: event.data ? event.data.text() : '' }; }
  event.waitUntil(self.registration.showNotification(dados.title || 'A3', {
    body: dados.body || '', icon: './icon-192.png', badge: './icon-192.png',
    tag: dados.tag || 'a3-push', data: { url: dados.url || './' }
  }));
});

self.addEventListener('message', (event) => {
  if (event.data && event.data.type === 'CHECK_NOW') event.waitUntil(atualizar().catch(function () {}));
  if (event.data && event.data.type === 'TESTAR') {
    event.waitUntil(self.registration.showNotification('A3 · teste de notificação', {
      body: 'Se esta notificação apareceu, o service worker está notificando de dentro do app.',
      icon: './icon-192.png', badge: './icon-192.png', tag: 'a3-teste', data: { url: './painel.html' }
    }));
  }
});

self.addEventListener('periodicsync', (event) => { if (event.tag === 'a3-refresh') event.waitUntil(atualizar().catch(function () {})); });
self.addEventListener('sync', (event) => { if (event.tag === 'a3-refresh-once') event.waitUntil(atualizar().catch(function () {})); });

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  const destino = (event.notification.data && event.notification.data.url) || './';
  event.waitUntil((async () => {
    const clientes = await self.clients.matchAll({ type: 'window', includeUncontrolled: true });
    for (const c of clientes) { if ('focus' in c) { c.navigate(destino); return c.focus(); } }
    if (self.clients.openWindow) return self.clients.openWindow(destino);
  })());
});
