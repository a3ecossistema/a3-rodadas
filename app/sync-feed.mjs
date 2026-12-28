#!/usr/bin/env node
/**
 * sync-feed.mjs — gera o data.json do aplicativo a partir do feed público do Blogger da A3.
 *
 * Uso:
 *   node sync-feed.mjs                 # grava ./data.json
 *   node sync-feed.mjs caminho.json    # grava no caminho indicado
 *   node sync-feed.mjs --max 30        # quantos posts trazer (padrão 30)
 *
 * Não precisa de conta, chave nem gasto. Só lê o feed público.
 */

const FEED = 'https://a3ecossistema.blogspot.com/feeds/posts/default?alt=json';
const args = process.argv.slice(2);
let max = 30;
const maxIdx = args.indexOf('--max');
if (maxIdx !== -1 && args[maxIdx + 1]) {
  max = Math.min(100, Math.max(1, parseInt(args[maxIdx + 1], 10) || 30));
  args.splice(maxIdx, 2);
}
const destino = args[0] || new URL('./data.json', import.meta.url).pathname;

function limparHtml(html) {
  return String(html || '')
    .replace(/<[^>]*>/g, ' ')
    .replace(/&nbsp;/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/\s+/g, ' ')
    .trim();
}

function cortar(texto, limite) {
  if (!texto) return '';
  if (texto.length <= limite) return texto;
  const corte = texto.slice(0, limite);
  const ultimoEspaco = corte.lastIndexOf(' ');
  return (ultimoEspaco > 40 ? corte.slice(0, ultimoEspaco) : corte) + '…';
}

async function principal() {
  const url = FEED + '&max-results=' + max;
  const resposta = await fetch(url, { headers: { 'User-Agent': 'A3-app/1.0' } });
  if (!resposta.ok) {
    throw new Error('feed respondeu HTTP ' + resposta.status);
  }
  const json = await resposta.json();
  const entradas = (json.feed && json.feed.entry) || [];

  const posts = entradas.map(function (e) {
    const linkAlt = (e.link || []).find(function (l) { return l.rel === 'alternate'; });
    const id = e.id && e.id.$t ? e.id.$t : (linkAlt ? linkAlt.href : '');
    return {
      id: id,
      title: limparHtml(e.title && e.title.$t),
      published: e.published && e.published.$t,
      updated: e.updated && e.updated.$t,
      link: linkAlt ? linkAlt.href : '',
      resumo: cortar(limparHtml(e.summary && e.summary.$t), 160)
    };
  }).filter(function (p) { return p.title && p.link; });

  const total = json.feed && json.feed.openSearch$totalResults
    ? parseInt(json.feed.openSearch$totalResults.$t, 10)
    : posts.length;

  const saida = {
    generated_at: new Date().toISOString(),
    source: 'https://a3ecossistema.blogspot.com/ (feed público)',
    total: total,
    trazidos: posts.length,
    posts: posts
  };

  const fs = await import('node:fs/promises');
  await fs.writeFile(destino, JSON.stringify(saida, null, 2) + '\n', 'utf8');
  console.log('ok: ' + posts.length + ' posts, total no feed ' + total + ' -> ' + destino);
  if (posts[0]) console.log('mais recente: ' + posts[0].title + ' (' + posts[0].published + ')');
}

principal().catch(function (e) {
  console.error('falhou: ' + e.message);
  process.exit(1);
});
