#!/usr/bin/env node
/**
 * promo/build.mjs — gerador de promo vertical de até 12 segundos.
 *
 * Entradas por negócio: nome, serviço, cidade e, opcionalmente,
 *   imagem  — arquivo de fundo (jpg/png); sem ele, o fundo é gerado localmente
 *   logo    — arquivo de logo; sem ele, a peça sai sem logo e sem placeholder
 *
 * Saída: MP4 1080x1920, até 12 s, com trilha instrumental sintetizada localmente,
 * texto grande o suficiente para ler no celular.
 *
 * Uso:
 *   node promo/build.mjs --nome "Padaria Aurora" --servico "pão quente das 6h às 10h" --cidade "Osasco"
 *   node promo/build.mjs --lote promo/exemplos.json        # vários de uma vez, sem ajuste manual
 *   node promo/build.mjs --lote ... --sem-registrar        # só renderiza, não mexe no videos.json
 *
 * Sem gasto, sem API, sem editor: ffmpeg + fonte do sistema + trilha em Node.
 * Grava em app/video/promo-<slug>.mp4 e registra em app/video/videos.json (tipo "promo-12s").
 */

import { execFileSync, spawnSync } from 'node:child_process';
import { writeFileSync, mkdirSync, existsSync, readFileSync, statSync, rmSync } from 'node:fs';
import { createHash } from 'node:crypto';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { gerarTrilha } from './trilha.mjs';
import { sintetizar, dividirFala, motores } from './voz.mjs';

const OUT_DIR = 'app/video';
const REGISTRO = join(OUT_DIR, 'videos.json');
const BASE = 'https://a3ecossistema.github.io/a3-rodadas/app/video';
const VERSAO_TECNICA = 7;
const MAX_SEGUNDOS = 12;

function fonte() {
  for (const f of [
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'
  ]) if (existsSync(f)) return f;
  throw new Error('nenhuma fonte encontrada');
}

function duracaoArquivo(arquivo) {
  const r = spawnSync('ffprobe', [
    '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=nw=1:nk=1', arquivo
  ], { encoding: 'utf8' });
  const d = Number(String(r.stdout || '').trim());
  return Number.isFinite(d) && d > 0 ? d : 0;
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
    if (a === '--sem-audio') { saida.semAudio = true; continue; }
    if (a === '--forcar') { saida.forcar = true; continue; }
    if (a === '--sem-voz') { saida.semVoz = true; continue; }
    if (a === '--sem-legenda') { saida.semLegenda = true; continue; }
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


/**
 * Divide uma sentença em blocos curtos de legenda e distribui o tempo da fala
 * entre eles por peso de caracteres. Devolve [{ texto, ini, fim, tamanho }].
 */
function tempoLegenda(texto, inicio, duracao, cartao, maxPalavras = 5, maxCaracteres = 34) {
  const lista = String(texto).trim().split(/\s+/).filter(Boolean);
  if (!lista.length) return [];
  // blocos de 3 a 5 palavras: divide por igual, para nao sobrar bloco de 1 ou 2
  const alvoBlocos = Math.max(1, Math.round(lista.length / 4));
  const porBloco = Math.min(maxPalavras, Math.max(3, Math.ceil(lista.length / alvoBlocos)));
  const blocos = [];
  for (let i = 0; i < lista.length; i += porBloco) {
    const pedaco = lista.slice(i, i + porBloco).join(' ');
    if (pedaco.length <= maxCaracteres) {
      blocos.push(pedaco);
    } else {
      const meio = Math.ceil(lista.slice(i, i + porBloco).length / 2);
      blocos.push(lista.slice(i, i + meio).join(' '));
      blocos.push(lista.slice(i + meio, i + porBloco).join(' '));
    }
  }

  // regra: a legenda carrega so o que nao esta escrito no cartao.
  // bloco que repete palavra do cartao fica de fora.
  const doCartao = new Set(palavras(cartao || '').filter(w => !PALAVRAS_VAZIAS.has(w)));
  const mantidos = blocos.map((b, i) => i).filter(i => !palavras(blocos[i])
    .filter(w => !PALAVRAS_VAZIAS.has(w))
    .some(w => doCartao.has(w)));
  if (!mantidos.length) return [];

  const pesos = blocos.map(b => b.length + 1);
  const soma = pesos.reduce((a, b) => a + b, 0) || 1;
  const tamanho = blocos.some(b => b.length > 22) ? 44 : 50;
  let t = inicio;
  return mantidos.map((i, k) => {
    const ultimo = k === mantidos.length - 1;
    const fatia = ultimo ? (inicio + duracao - t) : (duracao * pesos[i]) / soma;
    const ini = t;
    const fim = ultimo ? inicio + duracao : t + fatia;
    t = fim;
    return { texto: blocos[i], ini, fim, tamanho };
  });
}

const SEGUNDOS_CARTOES = [3.6, 4.4, 2.6];

function cartoes({ nome, servico, cidade }, duracaoTexto) {
  return [
    { linhas: quebrar(nome, 14), tamanho: 92, cor: '0xfaf8f4', segundos: SEGUNDOS_CARTOES[0], nota: quebrar(cidade, 26), notaTamanho: 44 },
    { linhas: quebrar(servico, 18), tamanho: 72, cor: '0xfaf8f4', segundos: SEGUNDOS_CARTOES[1] },
    { linhas: ['A3'], tamanho: 132, cor: '0xfaf8f4', segundos: SEGUNDOS_CARTOES[2], nota: [`vídeo promocional · ${duracaoTexto} s`], notaTamanho: 34 }
  ];
}

const PALAVRAS_VAZIAS = new Set(['a','as','o','os','de','da','das','do','dos','em','na','nas','no','nos',
  'com','e','para','por','um','uma','que','se','ao','aos','ou','mais','ja']);

/** Palavras normalizadas (sem acento, sem pontuacao, minusculas). */
function palavras(texto) {
  return String(texto)
    .normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, ' ')
    .trim()
    .split(/\s+/)
    .filter(Boolean);
}

function renderizar(entrada, opcoes = {}) {
  const { nome, servico, cidade } = entrada;
  if (!nome || !servico || !cidade) throw new Error('faltou nome, servico ou cidade');
  const F = fonte();
  const id = 'promo-' + slug(nome);
  mkdirSync(OUT_DIR, { recursive: true });
  const TMP = join(tmpdir(), 'a3promo-' + id);
  mkdirSync(TMP, { recursive: true });

  const total = SEGUNDOS_CARTOES.reduce((a, b) => a + b, 0);
  const duracaoTexto = opcoes.duracaoTexto || total.toFixed(1).replace('.', ',');
  const blocos = cartoes(entrada, duracaoTexto);
  if (total > MAX_SEGUNDOS) throw new Error('passou de ' + MAX_SEGUNDOS + 's: ' + total);

  const imagem = entrada.imagem && existsSync(entrada.imagem) ? entrada.imagem : null;
  const logo = entrada.logo && existsSync(entrada.logo) ? entrada.logo : null;

  const cadeia = [];
  if (imagem) {
    cadeia.push('[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,setsar=1,eq=brightness=0.04:saturation=1.25,gblur=sigma=2[bg]');
  } else {
    cadeia.push(`color=c=0x141414:s=1080x1920:d=${total.toFixed(2)}:r=30[bg]`);
  }
  // véu escuro para o texto ficar legível sobre qualquer fundo
  cadeia.push('[bg]drawbox=x=0:y=0:w=1080:h=1920:color=black@0.30:t=fill[veu]');

  let base = 'veu';
  if (logo) {
    cadeia.push(`[1:v]scale=300:-1,format=rgba[lg]`);
    cadeia.push(`[${base}][lg]overlay=x=(W-w)/2:y=190:format=auto[comlogo]`);
    base = 'comlogo';
  }

  let t = 0;
  let n = 0;
  const filtros = [
    `drawtext=fontfile=${F}:text='A3':fontsize=34:fontcolor=0xdedede:x=60:y=64`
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
        `:shadowcolor=black@0.65:shadowx=3:shadowy=4` +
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
          `drawtext=fontfile=${F}:textfile=${arquivo}:fontsize=${b.notaTamanho || 40}:fontcolor=0xd6d2cc` +
          `:shadowcolor=black@0.6:shadowx=2:shadowy=3` +
          `:x=(w-text_w)/2:y=${y}:enable='between(t,${ini.toFixed(2)},${fim.toFixed(2)})'`
        );
        y += Math.round((b.notaTamanho || 40) * 1.3);
      }
    }

    t = fim;
  }

  filtros.push('fade=t=in:st=0:d=0.4');
  filtros.push(`fade=t=out:st=${(total - 0.5).toFixed(2)}:d=0.5`);

  // ---- audio: trilha instrumental + voz (se houver motor e frase) + legenda ----
  const args = ['-y', '-hide_banner', '-loglevel', 'error'];
  if (imagem) {
    args.push('-loop', '1', '-t', total.toFixed(2), '-i', imagem);
  } else {
    args.push('-f', 'lavfi', '-i', `color=c=0x141414:s=1080x1920:d=${total.toFixed(2)}:r=30`);
  }
  if (logo) args.push('-i', logo);

  const voz = { pedida: Boolean(String(entrada.fala || '').trim()), entrou: false, engine: null, segundos: 0, motivo: null, partes: 0, legenda_blocos: 0 };
  const mixagens = [];
  let proximoIndice = 1 + (logo ? 1 : 0);

  if (!opcoes.semAudio) {
    const trilha = join(TMP, 'trilha.wav');
    gerarTrilha(total, trilha);
    const idxTrilha = proximoIndice++;
    args.push('-i', trilha);
    cadeia.push(`[${idxTrilha}:a]volume=0.42,afade=t=in:st=0:d=0.5[t0]`);
    mixagens.push('[t0]');

    if (voz.pedida && !opcoes.semVoz) {
      const partes = dividirFala(entrada.fala);
      const janelas = [{ inicio: 0.45, fim: blocos[0].segundos - 0.15 }, { inicio: 3.75, fim: 7.9 }];
      const alocadas = partes.length === 1
        ? [{ texto: partes[0], janela: janelas[1] }]
        : partes.slice(0, 2).map((t2, i) => ({ texto: t2, janela: janelas[i] }));
      let ok = 0;
      let segundosTotais = 0;
      const legendas = [];
      alocadas.forEach((alvo, i) => {
        const janela = alvo.janela.fim - alvo.janela.inicio;
        const arquivo = join(TMP, `voz${i}.wav`);
        const r = sintetizar(alvo.texto, arquivo, janela);
        if (!voz.engine && r.engine) voz.engine = r.engine;
        if (!r.entrou) { if (!voz.motivo) voz.motivo = r.motivo; return; }
        const idx = proximoIndice++;
        args.push('-i', arquivo);
        const atraso = Math.round(alvo.janela.inicio * 1000);
        cadeia.push(`[${idx}:a]aresample=44100,adelay=${atraso}|${atraso},volume=1.25[vz${i}]`);
        mixagens.push(`[vz${i}]`);
        ok += 1;
        segundosTotais += r.segundos;
        if (!opcoes.semLegenda) {
          const cartaoDoTrecho = i === 0 ? `${nome} ${cidade}` : servico;
          for (const bloco of tempoLegenda(alvo.texto, alvo.janela.inicio, r.segundos, cartaoDoTrecho)) legendas.push(bloco);
        }
      });
      voz.entrou = ok > 0;
      voz.partes = ok;
      voz.segundos = Number(segundosTotais.toFixed(2));
      if (!voz.entrou && !voz.motivo) voz.motivo = 'fala nao coube na janela do cartao';

      // legenda queimada: bloco curto por vez, abaixo do texto do cartao
      legendas.forEach((bl, i) => {
        const arquivo = join(TMP, `lg${i}.txt`);
        writeFileSync(arquivo, bl.texto, 'utf8');
        filtros.push(
          `drawtext=fontfile=${F}:textfile=${arquivo}:fontsize=${bl.tamanho}:fontcolor=0xffffff` +
          `:box=1:boxcolor=black@0.58:boxborderw=22:x=(w-text_w)/2:y=1470` +
          `:enable='between(t,${bl.ini.toFixed(2)},${bl.fim.toFixed(2)})'`
        );
      });
      voz.legenda_blocos = legendas.length;
    }

    if (mixagens.length > 1) {
      cadeia.push(`${mixagens.join('')}amix=inputs=${mixagens.length}:duration=first:dropout_transition=0:normalize=0[mix]`);
      cadeia.push(`[mix]alimiter=limit=0.94,afade=t=out:st=${(total - 0.9).toFixed(2)}:d=0.9[a]`);
    } else {
      cadeia.push(`[t0]afade=t=out:st=${(total - 0.9).toFixed(2)}:d=0.9[a]`);
    }
  }

  cadeia.push(`[${base}]${filtros.join(',')}[v]`);

  if (!opcoes.semAudio) {
    args.push('-map', '[v]', '-map', '[a]');
    args.push('-c:a', 'aac', '-b:a', '128k', '-ar', '44100');
  } else {
    args.push('-map', '[v]');
  }

  const saida = join(OUT_DIR, `${id}.mp4`);
  args.push(
    '-filter_complex', cadeia.join(';'),
    '-t', total.toFixed(2),
    '-r', '30',
    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '26',
    '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
    saida
  );
  execFileSync('ffmpeg', args, { stdio: 'inherit' });

  const poster = join(OUT_DIR, `${id}.jpg`);
  execFileSync('ffmpeg', [
    '-y', '-hide_banner', '-loglevel', 'error',
    '-ss', '0.8', '-i', saida, '-frames:v', '1', '-q:v', '4', poster
  ], { stdio: 'inherit' });

  // a assinatura mostra a duracao medida do proprio arquivo, nao um numero digitado
  const duracaoMedida = duracaoArquivo(saida);
  if (!opcoes.duracaoTexto && duracaoMedida > 0) {
    const real = duracaoMedida.toFixed(1).replace('.', ',');
    if (real !== duracaoTexto) {
      try { rmSync(TMP, { recursive: true, force: true }); } catch (e) {}
      return renderizar(entrada, { ...opcoes, duracaoTexto: real });
    }
  }

  const bytes = statSync(saida).size;
  const hash = createHash('sha256').update(readFileSync(saida)).digest('hex').slice(0, 16);

  try { rmSync(TMP, { recursive: true, force: true }); } catch (e) {}

  return {
    id,
    tipo: 'promo-12s',
    versao_tecnica: VERSAO_TECNICA,
    titulo: `${nome} — ${servico} (${cidade})`,
    entrada: { nome, servico, cidade, imagem: entrada.imagem || null, logo: entrada.logo || null, fala: entrada.fala || null },
    arquivo: `${BASE}/${id}.mp4`,
    poster: `${BASE}/${id}.jpg`,
    duracao_s: Number(total.toFixed(1)),
    duracao_medida_s: Number(duracaoMedida.toFixed(3)),
    duracao_na_assinatura: duracaoTexto,
    bytes,
    sha256_16: hash,
    tem_audio: !opcoes.semAudio,
    tem_voz: voz.entrou,
    tem_legenda: voz.legenda_blocos > 0,
    voz,
    tem_imagem: Boolean(imagem),
    tem_logo: Boolean(logo),
    gerado_em: new Date().toISOString(),
    tecnica: 'promo vertical 1080x1920, até 12 s, trilha instrumental sintetizada em Node, voz sintetizada localmente (piper ou espeak-ng, sem API paga) quando o motor esta disponivel, fundo por imagem do lote ou gerado localmente, logo opcional, tipografia por ffmpeg; sem editor, sem imagem de terceiro'
  };
}

function principal() {
  const args = argumentos(process.argv.slice(2));

  let entradas = [];
  if (args.lote) {
    entradas = JSON.parse(readFileSync(args.lote, 'utf8'));
  } else {
    entradas = [{ nome: args.nome, servico: args.servico, cidade: args.cidade, imagem: args.imagem, logo: args.logo, fala: args.fala }];
  }

  const registro = lerRegistro();
  const feitos = [];

  for (const e of entradas) {
    const id = 'promo-' + slug(e.nome);
    const existente = registro.videos.find(v => v.id === id);
    const arquivoExiste = existsSync(join(OUT_DIR, `${id}.mp4`));
    if (!args.forcar && existente && existente.versao_tecnica === VERSAO_TECNICA && arquivoExiste) {
      console.log('ja existe: ' + id);
      feitos.push(existente);
      continue;
    }
    console.log('renderizando: ' + id);
    const v = renderizar(e, { semAudio: Boolean(args.semAudio), semVoz: Boolean(args.semVoz), semLegenda: Boolean(args.semLegenda) });
    registro.videos = registro.videos.filter(x => x.id !== v.id);
    registro.videos.push(v);
    feitos.push(v);
    console.log(`ok ${v.id}: ${v.duracao_s}s, ${v.bytes} bytes, audio=${v.tem_audio}, voz=${v.tem_voz}${v.voz.entrou ? ' (' + v.voz.engine + ', ' + v.voz.segundos + 's)' : (v.voz.pedida ? ' (fora: ' + v.voz.motivo + ')' : '')}, imagem=${v.tem_imagem}, logo=${v.tem_logo}`);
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
