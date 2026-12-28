#!/usr/bin/env node
/**
 * promo/build.mjs — gerador de promo vertical de até 12 segundos.
 *
 * Entradas: nome do negócio, serviço oferecido, cidade.
 * Saída: MP4 1080x1920, até 12 s, texto grande o suficiente para ler no celular.
 *
 * Uso:
 *   node promo/build.mjs --nome "Padaria Aurora" --servico "pão quente das 6h às 10h" --cidade "Osasco"
 *   node promo/build.mjs --lote promo/exemplos.json        # vários de uma vez, sem ajuste manual
 *   node promo/build.mjs --lote ... --sem-registrar        # só renderiza, não mexe no videos.json
 *
 * Sem gasto, sem API, sem editor: ffmpeg + fonte do sistema.
 * Grava em app/video/promo-<slug>.mp4 e registra em app/video/videos.json (tipo "promo-12s").
 */

import { execFileSync } from 'node:child_process';
import { writeFileSync, mkdirSync, existsSync, readFileSync, statSync, rmSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { tmpdir } from 'node:os';
import { join } from 'node:path';

const OUT_DIR = 'app/video';
const REGISTRO = join(OUT_DIR, 'videos.json');
const BASE = 'https://a3ecossistema.github.io/a3-rodadas/app/video';
const VERSAO_TECNICA = 1;
const MAX_SEGUNDOS = 12;

function fonte() {
  for (const f of [
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'
  ]) if (existsSync(f)) return f;
  throw new Error('nenhuma fonte encontrada');
}

function slug(texto) {
  return String(texto)
    .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
    .slice(0, 48) || 'promo';
}

function quebrar(texto, largura) {
  const palavras = String(texto).trim().split(/\s+/);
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

function argumentos(argv) {
  const saida = {};
  for (let i = 0; i < argv.length; i++) {
    const a = argv[i];
    if (a === '--sem-registrar') { saida.semRegistrar = true; continue; }
    if (a.startsWith('--')) { saida[a.slice(2)] = argv[i + 1]; i++; }
  }
  return saida;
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

function cartoes({ nome, servico, cidade }) {
  return [
    { linhas: quebrar(nome, 14), tamanho: 92, cor: '0xfaf8f4', segundos: 3.6, nota: quebrar(cidade, 26), notaTamanho: 44 },
    { linhas: quebrar(servico, 18), tamanho: 72, cor: '0xfaf8f4', segundos: 4.4 },
    { linhas: ['A3'], tamanho: 132, cor: '0xfaf8f4', segundos: 2.6, nota: ['vídeo promocional · 12 s'], notaTamanho: 34 }
  ];
}

function renderizar(entrada) {
  const { nome, servico, cidade } = entrada;
  if (!nome || !servico || !cidade) throw new Error('faltou nome, servico ou cidade');
  const F = fonte();
  const id = 'promo-' + slug(nome);
  mkdirSync(OUT_DIR, { recursive: true });
  const TMP = join(tmpdir(), 'a3promo-' + id);
  mkdirSync(TMP, { recursive: true });

  const blocos = cartoes(entrada);
  const total = blocos.reduce((s, b) => s + b.segundos, 0);
  if (total > MAX_SEGUNDOS) throw new Error('passou de ' + MAX_SEGUNDOS + 's: ' + total);

  let t = 0;
  let n = 0;
  const filtros = [
    `drawtext=fontfile=${F}:text='A3':fontsize=34:fontcolor=0x6b6b6b:x=60:y=64`
  ];

  for (const b of blocos) {
    const alturaLinha = Math.round(b.tamanho * 1.28);
    const alturaNota = b.nota ? Math.round((b.notaTamanho || 40) * 1.3) * b.nota.length + 24 : 0;
    const alturaTotal = b.linhas.length * alturaLinha + alturaNota;
    let y = Math.round((1920 - alturaTotal) / 2);
    const ini = t;
    const fim = t + b.segundos;

    for (const linha of b.linhas) {
      const arquivo = join(TMP, `l${n}.txt`);
      writeFileSync(arquivo, linha, 'utf8');
      n += 1;
      filtros.push(
        `drawtext=fontfile=${F}:textfile=${arquivo}:fontsize=${b.tamanho}:fontcolor=${b.cor}` +
        `:x=(w-text_w)/2:y=${y}:enable='between(t,${ini.toFixed(2)},${fim.toFixed(2)})'`
      );
      y += alturaLinha;
    }

    if (b.nota) {
      for (const linha of b.nota) {
        const arquivo = join(TMP, `l${n}.txt`);
        writeFileSync(arquivo, linha, 'utf8');
        n += 1;
        filtros.push(
          `drawtext=fontfile=${F}:textfile=${arquivo}:fontsize=${b.notaTamanho || 40}:fontcolor=0x9a9a9a` +
          `:x=(w-text_w)/2:y=${y}:enable='between(t,${ini.toFixed(2)},${fim.toFixed(2)})'`
        );
        y += Math.round((b.notaTamanho || 40) * 1.3);
      }
    }

    t = fim;
  }

  filtros.push('fade=t=in:st=0:d=0.4');
  filtros.push(`fade=t=out:st=${(total - 0.5).toFixed(2)}:d=0.5`);

  const saida = join(OUT_DIR, `${id}.mp4`);
  execFileSync('ffmpeg', [
    '-y', '-hide_banner', '-loglevel', 'error',
    '-f', 'lavfi', '-i', `color=c=0x101010:s=1080x1920:d=${total.toFixed(2)}:r=30`,
    '-vf', filtros.join(','),
    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '26',
    '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
    saida
  ], { stdio: 'inherit' });

  const poster = join(OUT_DIR, `${id}.jpg`);
  execFileSync('ffmpeg', [
    '-y', '-hide_banner', '-loglevel', 'error',
    '-ss', '0.8', '-i', saida, '-frames:v', '1', '-q:v', '4', poster
  ], { stdio: 'inherit' });

  const bytes = statSync(saida).size;
  const hash = createHash('sha256').update(readFileSync(saida)).digest('hex').slice(0, 16);

  try { rmSync(TMP, { recursive: true, force: true }); } catch (e) {}

  return {
    id,
    tipo: 'promo-12s',
    versao_tecnica: VERSAO_TECNICA,
    titulo: `${nome} — ${servico} (${cidade})`,
    entrada: { nome, servico, cidade },
    arquivo: `${BASE}/${id}.mp4`,
    poster: `${BASE}/${id}.jpg`,
    duracao_s: Number(total.toFixed(1)),
    bytes,
    sha256_16: hash,
    gerado_em: new Date().toISOString(),
    tecnica: 'promo vertical 1080x1920, até 12 s, tipografia gerada por ffmpeg a partir de três entradas; sem trilha, sem imagem de terceiro, sem editor'
  };
}

function principal() {
  const args = argumentos(process.argv.slice(2));

  let entradas = [];
  if (args.lote) {
    entradas = JSON.parse(readFileSync(args.lote, 'utf8'));
  } else {
    entradas = [{ nome: args.nome, servico: args.servico, cidade: args.cidade }];
  }

  const registro = lerRegistro();
  const feitos = [];

  for (const e of entradas) {
    const id = 'promo-' + slug(e.nome);
    const existente = registro.videos.find(v => v.id === id);
    const arquivoExiste = existsSync(join(OUT_DIR, `${id}.mp4`));
    if (existente && existente.versao_tecnica === VERSAO_TECNICA && arquivoExiste) {
      console.log('ja existe: ' + id);
      feitos.push(existente);
      continue;
    }
    console.log('renderizando: ' + id);
    const v = renderizar(e);
    registro.videos = registro.videos.filter(x => x.id !== v.id);
    registro.videos.push(v);
    feitos.push(v);
    console.log(`ok ${v.id}: ${v.duracao_s}s, ${v.bytes} bytes`);
  }

  if (!args.semRegistrar) {
    registro.atualizado_em = new Date().toISOString();
    registro.videos = registro.videos.slice(-60);
    writeFileSync(REGISTRO, JSON.stringify(registro, null, 2) + '\n', 'utf8');
  }

  for (const v of feitos) console.log('URL ' + v.arquivo);
}

try {
  principal();
} catch (e) {
  console.error('falhou: ' + e.message);
  process.exit(1);
}
