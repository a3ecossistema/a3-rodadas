#!/usr/bin/env node
/**
 * produzir/build.mjs — construtor da etapa 03 (Produzir).
 *
 * Entrada: o texto que a A3 já publica no blog (feed público).
 * Saída: peça vertical 1080x1920 renderizada com ffmpeg, arquivo público no próprio repositório,
 *        com URL, hora e hash, registrada em app/video/videos.json.
 *
 * Sem gasto, sem conta nova, sem API paga. Roda no GitHub Actions (ffmpeg já vem na imagem).
 * Idempotente: só produz para post que ainda não tem peça.
 */

import { execFileSync } from 'node:child_process';
import { writeFileSync, mkdirSync, existsSync, readFileSync, statSync, rmSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const BLOG = 'https://a3ecossistema.blogspot.com';
const BASE = 'https://a3ecossistema.github.io/a3-rodadas/app';
const OUT_DIR = 'app/video';
const REGISTRO = join(OUT_DIR, 'videos.json');
const TMP = join(tmpdir(), 'a3cards');
const LIMITE_POR_EXECUCAO = 1;
const VERSAO_TECNICA = 2; // subir quando a forma de renderizar mudar: força re-render das peças antigas

function fonte() {
  const opcoes = [
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'
  ];
  for (const f of opcoes) if (existsSync(f)) return f;
  throw new Error('nenhuma fonte encontrada');
}

function limpar(html) {
  return String(html || '')
    .replace(/<script[\s\S]*?<\/script>/gi, ' ')
    .replace(/<style[\s\S]*?<\/style>/gi, ' ')
    .replace(/<[^>]+>/g, ' ')
    .replace(/&nbsp;/g, ' ')
    .replace(/&amp;/g, '&')
    .replace(/&quot;/g, '"')
    .replace(/&#39;/g, "'")
    .replace(/&lt;/g, '<')
    .replace(/&gt;/g, '>')
    .replace(/&[a-z]+;/gi, ' ')
    .replace(/\s+/g, ' ')
    .trim();
}

function quebrar(texto, largura) {
  const palavras = texto.split(' ');
  const linhas = [];
  let atual = '';
  for (const p of palavras) {
    if ((atual + ' ' + p).trim().length > largura) {
      if (atual) linhas.push(atual.trim());
      atual = p;
    } else {
      atual = (atual + ' ' + p).trim();
    }
  }
  if (atual) linhas.push(atual.trim());
  return linhas;
}

function quebrarUrl(url, max) {
  const linhas = [];
  let resto = url;
  let guarda = 0;
  while (resto.length > max && guarda++ < 20) {
    let corte = resto.lastIndexOf('/', max);
    if (corte < Math.floor(max * 0.5)) corte = max;
    let pedaco = resto.slice(0, corte);
    if (resto[corte] === '/') pedaco += '/';
    linhas.push(pedaco);
    resto = resto.slice(pedaco.length);
  }
  if (resto) linhas.push(resto);
  return linhas;
}

function frases(texto) {
  return texto
    .split(/(?<=[.!?])\s+/)
    .map(f => f.trim())
    .filter(f => f.length >= 45 && f.length <= 260);
}

function slugDe(link) {
  const partes = link.split('/');
  const ultimo = partes[partes.length - 1] || 'post';
  return ultimo.replace(/\.html?$/i, '').replace(/[^a-z0-9-]+/gi, '-').toLowerCase().slice(0, 60);
}

async function lerFeed() {
  const r = await fetch(`${BLOG}/feeds/posts/default?alt=json&max-results=12`, {
    headers: { 'User-Agent': 'a3-produzir/1.0' }
  });
  if (!r.ok) throw new Error('feed HTTP ' + r.status);
  const j = await r.json();
  return ((j.feed && j.feed.entry) || []).map(e => {
    const alt = (e.link || []).find(l => l.rel === 'alternate');
    return {
      id: (e.id && e.id.$t) || (alt ? alt.href : ''),
      titulo: limpar(e.title && e.title.$t),
      quando: (e.published && e.published.$t) || null,
      link: alt ? alt.href : '',
      texto: limpar((e.content && e.content.$t) || (e.summary && e.summary.$t) || '')
    };
  }).filter(p => p.titulo && p.link && p.texto);
}

function lerRegistro() {
  if (!existsSync(REGISTRO)) return { atualizado_em: null, videos: [] };
  try {
    const d = JSON.parse(readFileSync(REGISTRO, 'utf8'));
    if (!Array.isArray(d.videos)) d.videos = [];
    return d;
  } catch (e) {
    return { atualizado_em: null, videos: [] };
  }
}

function montarCartoes(post) {
  const cartoes = [];
  cartoes.push({ texto: post.titulo, tipo: 'titulo', segundos: 3.6 });

  const corpo = frases(post.texto).slice(0, 6);
  if (corpo.length === 0) {
    const resumo = post.texto.slice(0, 220);
    cartoes.push({ texto: resumo, tipo: 'corpo', segundos: 4.2 });
  } else {
    for (const f of corpo) {
      const pedacos = quebrar(f, 150);
      const grupos = [];
      for (let i = 0; i < pedacos.length; i += 4) grupos.push(pedacos.slice(i, i + 4).join(' '));
      for (const g of grupos) cartoes.push({ texto: g, tipo: 'corpo', segundos: 3.6 });
    }
  }

  const curtinho = post.link.replace('https://a3ecossistema.blogspot.com', 'a3ecossistema.blogspot.com');
  cartoes.push({ texto: 'Leia no A3\n' + curtinho, tipo: 'fim', segundos: 3.8 });
  return cartoes;
}

function renderizar(post) {
  const slug = slugDe(post.link);
  mkdirSync(OUT_DIR, { recursive: true });
  mkdirSync(TMP, { recursive: true });

  const cartoes = montarCartoes(post);
  const F = fonte();
  const larguras = { titulo: 22, corpo: 24, fim: 40 };
  const tamanhos = { titulo: 78, corpo: 62, fim: 40 };

  let t = 0;
  const partes = [];
  let contador = 0;

  cartoes.forEach((c) => {
    let linhas;
    if (c.tipo === 'fim') {
      linhas = c.texto.split('\n').flatMap(parte =>
        parte.includes(' ') ? quebrar(parte, 40) : quebrarUrl(parte, 40)
      );
    } else {
      linhas = quebrar(c.texto, larguras[c.tipo] || 24);
    }

    const tamanho = tamanhos[c.tipo] || 62;
    const alturaLinha = Math.round(tamanho * 1.35);
    const alturaBloco = linhas.length * alturaLinha;
    const y0 = Math.round((1920 - alturaBloco) / 2);
    const cor = c.tipo === 'fim' ? '0x9a9a9a' : '0xfaf8f4';

    const ini = t;
    const fim = t + c.segundos;

    linhas.forEach((linha, i) => {
      const arquivo = join(TMP, `c${contador}.txt`);
      writeFileSync(arquivo, linha, 'utf8');
      contador += 1;
      const y = y0 + i * alturaLinha;
      partes.push(
        `drawtext=fontfile=${F}:textfile=${arquivo}:fontsize=${tamanho}:fontcolor=${cor}` +
        `:x=(w-text_w)/2:y=${y}` +
        `:enable='between(t,${ini.toFixed(2)},${fim.toFixed(2)})'`
      );
    });

    t = fim;
  });

  const total = t;
  const saida = join(OUT_DIR, `${slug}.mp4`);
  const poster = join(OUT_DIR, `${slug}.jpg`);

  const cadeia = [
    `drawtext=fontfile=${F}:text='A3':fontsize=38:fontcolor=0x6b6b6b:x=64:y=70`,
    `drawtext=fontfile=${F}:text='produzido do texto publicado':fontsize=26:fontcolor=0x4a4a4a:x=64:y=h-96`,
    ...partes,
    `fade=t=in:st=0:d=0.5`,
    `fade=t=out:st=${(total - 0.6).toFixed(2)}:d=0.6`
  ].join(',');

  execFileSync('ffmpeg', [
    '-y', '-hide_banner', '-loglevel', 'error',
    '-f', 'lavfi', '-i', `color=c=0x101010:s=1080x1920:d=${total.toFixed(2)}:r=30`,
    '-vf', cadeia,
    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '26',
    '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
    saida
  ], { stdio: 'inherit' });

  execFileSync('ffmpeg', [
    '-y', '-hide_banner', '-loglevel', 'error',
    '-ss', '1.2', '-i', saida, '-frames:v', '1', '-q:v', '4', poster
  ], { stdio: 'inherit' });

  const bytes = statSync(saida).size;
  const hash = createHash('sha256').update(readFileSync(saida)).digest('hex').slice(0, 16);

  return {
    id: slug,
    versao_tecnica: VERSAO_TECNICA,
    titulo: post.titulo,
    post: post.link,
    publicado_no_blog: post.quando,
    arquivo: `${BASE}/video/${slug}.mp4`,
    poster: `${BASE}/video/${slug}.jpg`,
    cartoes: cartoes.length,
    linhas: contador,
    duracao_s: Number(total.toFixed(1)),
    bytes,
    sha256_16: hash,
    gerado_em: new Date().toISOString(),
    tecnica: 'tipografia em vídeo vertical 1080x1920, H.264, uma linha por camada de texto, gerada por ffmpeg a partir do texto do post; sem trilha e sem imagem de terceiro'
  };
}

async function principal() {
  const posts = await lerFeed();
  if (!posts.length) throw new Error('nenhum post no feed');

  const registro = lerRegistro();
  const porId = new Map(registro.videos.map(v => [v.id, v]));

  const pendentes = posts.filter(p => {
    const existente = porId.get(slugDe(p.link));
    if (!existente) return true;
    return existente.versao_tecnica !== VERSAO_TECNICA;
  }).slice(0, LIMITE_POR_EXECUCAO);
  if (pendentes.length === 0) {
    console.log('nada a produzir: os posts recentes já têm peça');
    return;
  }

  for (const post of pendentes) {
    console.log('produzindo: ' + post.titulo);
    const v = renderizar(post);
    registro.videos = registro.videos.filter(x => x.id !== v.id);
    registro.videos.push(v);
    console.log(`ok ${v.id}: ${v.duracao_s}s, ${v.bytes} bytes, sha ${v.sha256_16}`);
  }

  registro.atualizado_em = new Date().toISOString();
  // sem corte: com slice(-40) cada peca nova do blog empurrava cinco antigas
  // para fora do registro, e o painel passava a contar menos pecas do que existem
  writeFileSync(REGISTRO, JSON.stringify(registro, null, 2) + '\n', 'utf8');
  try { rmSync(TMP, { recursive: true, force: true }); } catch (e) {}
  console.log('registro: ' + registro.videos.length + ' peças');
}

principal().catch(e => {
  console.error('falhou: ' + e.message);
  process.exit(1);
});
