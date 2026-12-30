#!/usr/bin/env node
/**
 * estado/build.mjs — monta app/estado.json com as oito etapas.
 *
 * Regra central: cada etapa mostra o que foi CONSTRUÍDO e PUBLICADO, com hora e link de prova.
 * Etapa sem construtor medido aparece como zero e marcada NÃO VERIFICADO. Nunca "em andamento".
 *
 * Fontes (todas públicas, sem chave, sem gasto):
 *  - git log do próprio repositório (commits, arquivos, datas)
 *  - feed público do Blogger da A3
 *  - API pública de execuções do GitHub Actions (para a etapa Operar)
 *
 * Roda no GitHub Actions de hora em hora (workflow "Estado das oito etapas").
 */

import { execSync } from 'node:child_process';
import { writeFileSync, existsSync, mkdirSync, readFileSync, readdirSync } from 'node:fs';

const REPO = process.env.GITHUB_REPOSITORY || 'a3ecossistema/a3-rodadas';
const SERVER = process.env.GITHUB_SERVER_URL || 'https://github.com';
const RUN_ID = process.env.GITHUB_RUN_ID || '';
const BASE = `https://a3ecossistema.github.io/a3-rodadas`;
const BLOG = 'https://a3ecossistema.blogspot.com';

function git(cmd) {
  try {
    return execSync('git ' + cmd, { encoding: 'utf8', maxBuffer: 32 * 1024 * 1024 }).trim();
  } catch (e) {
    return '';
  }
}

function commits(limit = 400) {
  const raw = git(`log -n ${limit} --date=iso-strict --pretty=format:%H%x1f%cI%x1f%s%x1e`);
  if (!raw) return [];
  return raw.split('\x1e').map(l => l.trim()).filter(Boolean).map(l => {
    const [sha, quando, assunto] = l.split('\x1f');
    return { sha: sha.slice(0, 10), quando, assunto };
  });
}

function ultimoCommitDoArquivo(caminho) {
  const raw = git(`log -1 --date=iso-strict --pretty=format:%cI%x1f%s -- "${caminho}"`);
  if (!raw) return null;
  const [quando, assunto] = raw.split('\x1f');
  return { quando, assunto };
}

function linkDoArquivo(caminho) {
  return `${SERVER}/${REPO}/blob/main/${caminho}`;
}

function linkPublico(caminho) {
  // o arquivo e servido no caminho em que esta no repositorio: app/sw.js -> /app/sw.js
  if (caminho.startsWith('app/')) return `${BASE}/${caminho}`;
  if (caminho === 'index.html') return `${BASE}/`;
  return linkDoArquivo(caminho);
}

/** Status HTTP de uma URL publica; null quando nem respondeu. */
async function statusDe(url) {
  try {
    const r = await fetch(url, { headers: { 'User-Agent': 'a3-estado/1.0' } });
    return r.status;
  } catch (e) {
    return null;
  }
}

async function lerBlog() {
  const url = `${BLOG}/feeds/posts/default?alt=json&max-results=100`;
  const r = await fetch(url, { headers: { 'User-Agent': 'a3-estado/1.0' } });
  if (!r.ok) throw new Error('feed HTTP ' + r.status);
  const j = await r.json();
  const entradas = (j.feed && j.feed.entry) || [];
  return entradas.map(e => {
    const alt = (e.link || []).find(l => l.rel === 'alternate');
    return {
      id: e.id && e.id.$t,
      titulo: (e.title && e.title.$t || '').trim(),
      quando: e.published && e.published.$t,
      link: alt ? alt.href : ''
    };
  }).filter(p => p.titulo && p.link);
}

function lerProduzidos() {
  const caminho = 'app/video/videos.json';
  if (!existsSync(caminho)) return { ok: false, itens: [] };
  try {
    const d = JSON.parse(readFileSync(caminho, 'utf8'));
    const itens = (d.videos || []).map(v => ({
      titulo: v.titulo + ' · ' + v.duracao_s + 's',
      quando: v.gerado_em,
      link: v.arquivo,
      detalhe: v.tecnica || ''
    }));
    return { ok: true, itens };
  } catch (e) {
    return { ok: false, itens: [] };
  }
}

async function lerExecucoes() {
  const url = `https://api.github.com/repos/${REPO}/actions/runs?per_page=30`;
  const r = await fetch(url, { headers: { 'Accept': 'application/vnd.github+json', 'User-Agent': 'a3-estado/1.0' } });
  if (!r.ok) throw new Error('actions HTTP ' + r.status);
  const j = await r.json();
  const runs = (j.workflow_runs || []).filter(x => x.conclusion === 'success');
  return runs.map(x => ({
    quando: x.updated_at || x.created_at,
    link: x.html_url,
    titulo: (x.name || 'execução') + ' · ' + (x.conclusion || x.status) + (x.path && x.path.includes('estado') ? ' (relógio do painel)' : ''),
    status: x.status,
    conclusao: x.conclusion
  }));
}

function ordenar(itens) {
  return itens.filter(Boolean).sort((a, b) => Date.parse(b.quando || 0) - Date.parse(a.quando || 0));
}

function etapa({ id, nome, o_que_mede, fonte, itens, verificado, ...extra }) {
  const lista = ordenar(itens || []);
  return {
    id,
    nome,
    o_que_mede,
    fonte,
    verificado: !!verificado,
    total: lista.length,
    ...extra,
    ultimo: lista[0] || null,
    itens: lista.slice(0, 6)
  };
}

/** Todas as paginas HTML do repositorio, medidas por status HTTP. */
async function paginasConstruidas() {
  const pastas = ['.', 'app', 'app/segmentos'];
  const caminhos = [];
  for (const pasta of pastas) {
    if (!existsSync(pasta)) continue;
    for (const f of readdirSync(pasta)) {
      if (!f.endsWith('.html')) continue;
      caminhos.push(pasta === '.' ? f : `${pasta}/${f}`);
    }
  }
  const unicos = [...new Set(caminhos)].sort();
  const itens = [];
  let ok = 0;
  for (const caminho of unicos) {
    const url = linkPublico(caminho);
    const status = await statusDe(url);
    if (status === 200) {
      ok += 1;
      const ult = ultimoCommitDoArquivo(caminho);
      itens.push({
        titulo: caminho,
        quando: ult ? ult.quando : null,
        link: url,
        detalhe: 'HTTP 200' + (ult ? ' · ' + ult.assunto : '')
      });
    } else {
      itens.push({
        titulo: caminho,
        quando: null,
        link: url,
        detalhe: 'FALHA: HTTP ' + (status === null ? 'sem resposta' : status),
        falha: true
      });
    }
  }
  // arquivos do app que tambem precisam abrir: manifest, service worker e dados
  let arquivosOk = 0;
  for (const caminho of ['app/manifest.webmanifest', 'app/sw.js', 'app/data.json']) {
    if (!existsSync(caminho)) continue;
    const url = linkPublico(caminho);
    const status = await statusDe(url);
    if (status === 200) arquivosOk += 1;
    itens.push({
      titulo: caminho,
      quando: (ultimoCommitDoArquivo(caminho) || {}).quando || null,
      link: url,
      detalhe: status === 200 ? 'HTTP 200' : 'FALHA: HTTP ' + (status === null ? 'sem resposta' : status),
      falha: status !== 200
    });
  }
  return { itens, testadas: unicos.length, ok, arquivos_ok: arquivosOk, quando: new Date().toISOString() };
}

function documentos() {
  const caminhos = ['README.md', 'resumo.md', 'index.html', 'build_registry.py', 'app/README.md'];
  return caminhos.filter(c => existsSync(c)).map(c => {
    const ult = ultimoCommitDoArquivo(c);
    return {
      titulo: c,
      quando: ult ? ult.quando : null,
      link: linkPublico(c),
      detalhe: ult ? ult.assunto : ''
    };
  });
}

async function principal() {
  const log = commits();
  const blog = await lerBlog();

  let execucoes = [];
  let execucoesOk = true;
  try {
    execucoes = await lerExecucoes();
  } catch (e) {
    execucoesOk = false;
  }

  const manutencao = log.filter(c => /fix|corrig|correção|correcao|atualiz|remove|ajust|revert/i.test(c.assunto))
    .map(c => ({ titulo: c.assunto, quando: c.quando, link: `${SERVER}/${REPO}/commit/${c.sha}` }));

  const entregas = log.filter(c => /^(add|novo|nova|cria|publica|publicação)/i.test(c.assunto))
    .map(c => ({ titulo: c.assunto, quando: c.quando, link: `${SERVER}/${REPO}/commit/${c.sha}` }));

  const produzidos = lerProduzidos();

  const construidas = await paginasConstruidas();

  const etapas = [
    etapa({
      id: 'conceber',
      nome: 'Conceber',
      o_que_mede: 'documentos de tese, registro de investigação e README publicados no repositório',
      fonte: 'git log por arquivo',
      itens: documentos(),
      verificado: true
    }),
    etapa({
      id: 'criar',
      nome: 'Criar',
      o_que_mede: 'conteúdo editorial publicado no blog, com URL própria',
      fonte: 'feed público do Blogger',
      itens: blog.map(p => ({ titulo: p.titulo, quando: p.quando, link: p.link })),
      verificado: true
    }),
    etapa({
      id: 'produzir',
      nome: 'Produzir',
      o_que_mede: 'peça audiovisual renderizada a partir do texto publicado, com arquivo público e URL própria',
      fonte: produzidos.ok ? 'app/video/videos.json (renderizado por ffmpeg no Actions)' : 'registro de vídeos ainda não existe',
      itens: produzidos.itens,
      verificado: produzidos.ok
    }),
    etapa({
      id: 'construir',
      nome: 'Construir',
      o_que_mede: 'paginas publicadas e servidas, medidas por status HTTP (nao por lista fixa de arquivos)',
      fonte: 'todas as paginas HTML do repositorio, verificadas por HTTP em ' + (construidas.quando || ''),
      itens: construidas.itens,
      verificado: true,
      paginas_testadas: construidas.testadas,
      paginas_ok: construidas.ok,
      arquivos_ok: construidas.arquivos_ok,
      verificacao_em: construidas.quando
    }),
    etapa({
      id: 'operar',
      nome: 'Operar',
      o_que_mede: 'execuções automáticas concluídas no repositório',
      fonte: 'API de execuções do GitHub Actions',
      itens: execucoesOk ? execucoes.map(x => ({ titulo: x.titulo, quando: x.quando, link: x.link })) : [],
      verificado: execucoesOk
    }),
    etapa({
      id: 'comercializar',
      nome: 'Comercializar',
      o_que_mede: 'oferta publicada com preço e caminho de compra',
      fonte: 'nenhuma fonte pública ligada (marketplaces e propostas não são lidos aqui)',
      itens: [],
      verificado: false
    }),
    etapa({
      id: 'manter',
      nome: 'Manter',
      o_que_mede: 'correções e atualizações commitadas',
      fonte: 'assuntos de commit (fix, corrige, atualiza, remove, ajusta)',
      itens: manutencao,
      verificado: true
    }),
    etapa({
      id: 'expandir',
      nome: 'Expandir',
      o_que_mede: 'entregas novas commitadas, além do blog',
      fonte: 'assuntos de commit (add, novo, cria, publica)',
      itens: entregas,
      verificado: true
    })
  ];

  const estado = {
    gerado_em: new Date().toISOString(),
    verificacao: {
      em: construidas.quando,
      paginas_testadas: construidas.testadas,
      paginas_ok: construidas.ok,
      regra: 'a hora acima e a da verificacao HTTP das paginas; a data de cada item e a do ultimo commit que tocou o arquivo, nao a da verificacao'
    },
    relogio: 'GitHub Actions (execução ' + (RUN_ID || 'manual') + ')',
    repositorio: REPO,
    workflow: `${SERVER}/${REPO}/actions/workflows/estado.yml`,
    regra: 'cada etapa mostra o que foi construído e publicado, com hora e link de prova; etapa sem construtor medido aparece como zero e NÃO VERIFICADO',
    commits_totais: log.length,
    etapas
  };

  mkdirSync('app', { recursive: true });
  writeFileSync('app/estado.json', JSON.stringify(estado, null, 2) + '\n', 'utf8');
  console.log('estado.json gerado: ' + etapas.map(e => `${e.nome}=${e.total}`).join(' '));
}

principal().catch(e => {
  console.error('falhou: ' + e.message);
  process.exit(1);
});
