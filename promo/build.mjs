#!/usr/bin/env node
/**
 * promo/build.mjs — gerador de promo vertical de até 12 segundos.
 *
 * Entradas por negócio: nome, serviço, cidade e, opcionalmente,
 *   imagem  — arquivo de fundo (jpg/png); sem ele, o fundo é gerado localmente
 *   logo    — arquivo de logo; sem ele, a peça sai sem logo e sem placeholder
 *
 * Saída: dois formatos por peça, até 12 s, mesmo conteúdo, mesma fala, mesma legenda:
 *   vertical 1080x1920 (padrão) e quadrado 1080x1080 (feed e onde o vertical não serve).
 *   O quadrado tem layout próprio (tipografia e alturas próprias), não é o vertical cortado.
 *   Trilha instrumental sintetizada localmente, texto grande o suficiente para ler no celular.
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
import { gerarFundo } from './fundo.mjs';

const OUT_DIR = process.env.A3_OUT_DIR || 'app/video';
const REGISTRO = process.env.A3_REGISTRO || join(OUT_DIR, 'videos.json');

// formatos: mesma peça, dois enquadramentos. O quadrado tem layout próprio.
const FORMATOS = {
  vertical: { id: 'vertical', rotulo: 'vertical 1080x1920', largura: 1080, altura: 1920, sufixo: '',
    escala: 1, logoLargura: 300, logoY: 190, marcaX: 60, marcaY: 64, legendaY: 1470, marcaFonte: 34 },
  quadrado: { id: 'quadrado', rotulo: 'quadrado 1080x1080', largura: 1080, altura: 1080, sufixo: '-quadrado',
    escala: 0.8, logoLargura: 220, logoY: 104, marcaX: 44, marcaY: 44, legendaY: 930, marcaFonte: 28 }
};
const BASE = 'https://a3ecossistema.github.io/a3-rodadas/app/video';
const VERSAO_TECNICA = 14;
const MAX_SEGUNDOS = 12;

function fonte() {
  for (const f of [
    '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',
    '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf',
    '/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf'
  ]) if (existsSync(f)) return f;
  throw new Error('nenhuma fonte encontrada');
}

// Guarda de acento: o desenho já mostrou palavra sem acento (pao, servico,
// suspensao). A causa foi o texto de entrada, não a fonte. Isto avisa quando
// uma peça vai sair com palavra sem acento, para não voltar em silêncio.
const SEM_ACENTO = ['pao','paes','servico','servicos','suspensao','racao','ate',
  'voce','orcamento','revisao','diagnostico','mecanica','classico','rapida','preco',
  'familia','sacolao','manha','cartoes','impressao','copia','encadernacao',
  'plastificacao','hidratacao','sensivel','eletronico','oleo','frances','cafe',
  'comecar','hortifruti','oculos','coracao','nao','sao','tres','avos'];

// Acento no texto: o dado de entrada chegou sem acento (pao, servico,
// suspensao) e a peça saiu com a palavra errada. O gerador conserta aqui, na
// leitura da entrada, para valer para qualquer peça refeita — mesmo que o
// registro ainda guarde a versão sem acento. Mapa fechado, palavra por palavra.
const ACENTOS = {
  'ate': 'até', 'manha': 'manhã', 'pao': 'pão', 'paes': 'pães',
  'diagnostico': 'diagnóstico', 'impressao': 'impressão', 'voce': 'você',
  'varias': 'várias', 'suspensao': 'suspensão', 'servico': 'serviço',
  'servicos': 'serviços', 'sensivel': 'sensível', 'sacolao': 'sacolão',
  'revisao': 'revisão', 'rapida': 'rápida', 'racao': 'ração',
  'plastificacao': 'plastificação', 'orcamento': 'orçamento', 'oleo': 'óleo',
  'mecanica': 'mecânica', 'hidratacao': 'hidratação', 'frances': 'francês',
  'familia': 'família', 'encadernacao': 'encadernação',
  'eletronico': 'eletrônico', 'copia': 'cópia', 'classico': 'clássico',
  'cartoes': 'cartões', 'cafe': 'café', 'preco': 'preço',
  'comecar': 'começar', 'hortifruti': 'hortifrúti', 'oculos': 'óculos',
  'coracao': 'coração', 'nao': 'não', 'sao': 'são', 'tres': 'três',
  'avos': 'avós'
};

// Frases em que o "e" é o verbo "é". Vão fechadas, uma por uma: trocar todo
// "e" por "é" estragaria a conjunção.
const FRASES_COM_E_VERBO = [
  ['A carne e cortada', 'A carne é cortada'],
  ['O adestramento e em grupo pequeno', 'O adestramento é em grupo pequeno'],
  ['animal e essa pessoa', 'animal é essa pessoa'],
  ['Abrimos as cinco', 'Abrimos às cinco'],
  ['quentinho as nove', 'quentinho às nove']
];

// Nomes de cidade com acento dentro da palavra: o mapa de palavras não pega,
// porque "Carapicuiba" é uma palavra só.
const CIDADES = {
  'Carapicuiba': 'Carapicuíba',
  'Sao Paulo': 'São Paulo',
  'Sao Bernardo do Campo': 'São Bernardo do Campo',
  'Sao Caetano do Sul': 'São Caetano do Sul',
  'Santana de Parnaiba': 'Santana de Parnaíba',
  'Embu das Artes': 'Embu das Artes'
};

function comAcentoNaCidade(cidade) {
  const t = String(cidade || '').trim();
  if (CIDADES[t]) return CIDADES[t];
  return comAcento(t);
}

function comAcento(texto) {
  let saida = String(texto || '');
  for (const [de, para] of FRASES_COM_E_VERBO) saida = saida.split(de).join(para);
  return saida.replace(/[A-Za-zÀ-ÿ]+/g, (palavra) => {
    const chave = palavra.toLowerCase();
    if (!(chave in ACENTOS)) return palavra;
    const nova = ACENTOS[chave];
    return palavra[0] === palavra[0].toUpperCase() ? nova[0].toUpperCase() + nova.slice(1) : nova;
  });
}

function acentosSuspeitos(...textos) {
  const achados = new Set();
  for (const t of textos) {
    const palavras = String(t || '').toLowerCase().match(/[a-zà-ÿ]+/g) || [];
    for (const p of palavras) if (SEM_ACENTO.includes(p)) achados.add(p);
  }
  return [...achados];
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
    if (a === '--so-quadrado') { saida.soQuadrado = true; continue; }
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
 * Legenda por frase inteira: divide a fala em sentenças, quebra cada uma em
 * linhas e distribui o tempo da fala entre elas por peso de caracteres.
 * Nunca corta no meio de uma frase: cada legenda é uma frase completa.
 */
function tempoLegenda(texto, inicio, duracao, cartao) {
  const t = String(texto || '').trim();
  if (!t) return [];
  // sentenças: corta em . ! ? e mantém o sinal junto
  const frases = t.split(/(?<=[.!?])\s+/).map((f) => f.trim()).filter(Boolean);
  const lista = frases.length ? frases : [t];

  // regra que já existia: a legenda não repete o que está escrito no cartão.
  // Se a regra deixar tudo de fora, a legenda entra assim mesmo: peça muda não serve.
  const doCartao = new Set(palavras(cartao || '').filter((w) => !PALAVRAS_VAZIAS.has(w)));
  const uteis = lista.filter((f) => !palavras(f)
    .filter((w) => !PALAVRAS_VAZIAS.has(w))
    .every((w) => doCartao.has(w)));
  const escolhidas = uteis.length ? uteis : lista;

  const pesos = escolhidas.map((f) => f.length + 1);
  const soma = pesos.reduce((a, b) => a + b, 0) || 1;
  const maior = Math.max(...escolhidas.map((f) => f.length));
  const tamanho = maior > 90 ? 38 : maior > 60 ? 42 : 46;

  let t2 = inicio;
  return escolhidas.map((frase, k) => {
    const ultima = k === escolhidas.length - 1;
    const fatia = ultima ? (inicio + duracao - t2) : (duracao * pesos[k]) / soma;
    const ini = t2;
    const fim = ultima ? inicio + duracao : t2 + fatia;
    t2 = fim;
    // quebra em linhas de até 30 caracteres, no máximo 3 linhas
    const linhas = [];
    let atual = '';
    for (const p of frase.split(/\s+/)) {
      if ((atual + ' ' + p).trim().length > 30 && atual) { linhas.push(atual.trim()); atual = p; }
      else atual = (atual + ' ' + p).trim();
    }
    if (atual) linhas.push(atual.trim());
    const textoFinal = linhas.slice(0, 3).join('\n');
    return { texto: textoFinal, ini, fim, tamanho };
  });
}

const SEGUNDOS_CARTOES = [3.6, 4.4, 2.6];
const DESTINO_SITE = 'a3ecossistema.github.io/a3-rodadas';


function cartoes({ nome, servico, cidade, contato }, escala = 1, segundos = SEGUNDOS_CARTOES) {
  const t = n => Math.round(n * escala);
  const temContato = Boolean(String(contato || '').trim());
  // cartao final: contato do negocio quando existe; sem contato, so a marca.
  // duracao nunca aparece na tela.
  // cartão final: contato do negócio quando existe; sem contato, o destino
  // público do site (peça de guia precisa de caminho, não de marca solta).
  const final = temContato
    ? { linhas: quebrar(contato, 24), tamanho: t(60), cor: '0xfaf8f4', segundos: segundos[2] }
    : { linhas: ['a3ecossistema.github.io', '/a3-rodadas'], tamanho: t(44), cor: '0xfaf8f4', segundos: segundos[2] };
  return [
    { linhas: quebrar(nome, 14), tamanho: t(92), cor: '0xfaf8f4', segundos: segundos[0], nota: quebrar(cidade, 26), notaTamanho: t(44) },
    { linhas: quebrar(servico, 18), tamanho: t(72), cor: '0xfaf8f4', segundos: segundos[1] },
    final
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

const PALETAS = [
  ['#2b1d18', '#0e0b0a', '#8a5a3b'],
  ['#12212b', '#0a0f14', '#3f7f8c'],
  ['#2a1622', '#0d0a0e', '#8c5a74'],
  ['#1d2413', '#0b0d09', '#6f8a4a'],
  ['#241a2e', '#0c0a12', '#7a5c9e'],
  ['#2e2013', '#100c08', '#b08340'],
  ['#14211c', '#090f0c', '#4f8a72'],
  ['#2b1418', '#100809', '#9c5058']
];

function hashEntrada(e) {
  const campos = ['nome', 'servico', 'cidade', 'fala', 'contato', 'imagem', 'logo', 'foto_url', 'logo_url']
    .map(k => String(e[k] == null ? '' : e[k]).trim())
    .join('\u0001');
  return createHash('sha256').update(campos).digest('hex').slice(0, 16);
}

// fundo proprio por negocio quando o pedido nao traz imagem
function fundoDoPedido(id) {
  const n = createHash('sha256').update(id).digest();
  const paleta = PALETAS[n[0] % PALETAS.length];
  const arquivo = join('promo', 'fundos', `${id}.jpg`);
  if (!existsSync(arquivo)) {
    gerarFundo({ arquivo, cor1: paleta[0], cor2: paleta[1], cor3: paleta[2], semente: 11 + (n[1] % 97) });
  }
  return arquivo;
}

// campos obrigatorios: falhar cedo e com mensagem clara em vez de gerar peca quebrada
function validarEntrada(e, estrito) {
  const vazios = [];
  const tem = k => String(e[k] == null ? '' : e[k]).trim().length > 0;
  for (const k of ['nome', 'servico', 'cidade']) if (!tem(k)) vazios.push(k);
  if (estrito && !tem('fala')) vazios.push('fala');
  if (vazios.length) {
    throw new Error('campos obrigatorios vazios: ' + vazios.join(', ') +
      '. Pedido nao gera peca. Preencha: nome, servico, cidade e frase falada (contato e opcional).');
  }
}

// baixa uma imagem de URL e confere que e imagem de verdade (ffprobe).
// nunca lanca: devolve o motivo para o registro e a peca segue com o fundo gerado.
function baixarImagem(url, prefixo) {
  const info = { url, baixou: false, motivo: null, largura: null, altura: null };
  const limpo = String(url || '').trim();
  if (!limpo) { info.motivo = 'url vazia'; return info; }
  if (!/^https?:\/\//i.test(limpo)) { info.motivo = 'url nao e http(s)'; return info; }
  const destino = join(tmpdir(), `${prefixo}-${Date.now()}.img`);
  const baixou = spawnSync('curl', ['-fsSL', '--max-time', '30', '-o', destino, limpo], { encoding: 'utf8' });
  if (baixou.status !== 0) {
    info.motivo = 'download falhou' + (baixou.stderr ? ': ' + String(baixou.stderr).trim().slice(0, 120) : '');
    return info;
  }
  if (!existsSync(destino) || statSync(destino).size === 0) { info.motivo = 'arquivo vazio'; return info; }
  const probe = spawnSync('ffprobe', ['-v', 'error', '-select_streams', 'v:0',
    '-show_entries', 'stream=width,height', '-of', 'csv=p=0', destino], { encoding: 'utf8' });
  const saida = String(probe.stdout || '').trim();
  if (probe.status !== 0 || !/^\d+,\d+/.test(saida)) {
    info.motivo = 'nao e imagem valida';
    try { rmSync(destino, { force: true }); } catch (e) {}
    return info;
  }
  const [largura, altura] = saida.split(',').map(Number);
  info.baixou = true;
  info.arquivo = destino;
  info.largura = largura;
  info.altura = altura;
  return info;
}

function renderizar(entrada, opcoes = {}) {
  const nome = comAcento(entrada.nome);
  const servico = comAcento(entrada.servico);
  const cidade = comAcentoNaCidade(entrada.cidade);
  const falaEntrada = comAcento(String(entrada.fala || '').trim());
  const entradaCorrigida = { ...entrada, nome, servico, cidade, fala: falaEntrada };
  const suspeitos = acentosSuspeitos(nome, servico, falaEntrada);
  if (suspeitos.length) console.log('aviso: texto sem acento em ' + (entrada.nome || '?') + ': ' + suspeitos.join(', '));
  if (!nome || !servico || !cidade) throw new Error('faltou nome, servico ou cidade');
  const F = fonte();
  const FMT = FORMATOS[opcoes.formato || 'vertical'] || FORMATOS.vertical;
  const LARG = FMT.largura;
  const ALT = FMT.altura;
  const id = 'promo-' + slug(nome);
  mkdirSync(OUT_DIR, { recursive: true });
  const TMP = join(tmpdir(), 'a3promo-' + id + FMT.sufixo);
  mkdirSync(TMP, { recursive: true });

  // ---- plano de tempo: a fala manda, não o contrário ------------------------
  // Sintetiza a fala inteira sem apertar a janela (janela = 12 s, então o motor
  // não acelera), mede a duração natural e estica o cartão da pergunta até caber.
  // Se nem em 12 s couber, encurta a frase por regra e registra o corte.
  const D1 = SEGUNDOS_CARTOES[0];
  const D3 = SEGUNDOS_CARTOES[2];
  let falaTexto = falaEntrada;
  let dVoz = 0;
  let vozArquivo = null;
  let vozEngine = null;
  let vozMotivo = null;
  let falaEncurtada = false;
  const pede = falaTexto && !opcoes.semVoz;

  if (pede) {
    for (let tentativa = 0; tentativa < 6; tentativa++) {
      const arquivo = join(TMP, 'voz-natural.wav');
      const r = sintetizar(falaTexto, arquivo, MAX_SEGUNDOS);
      if (!r.entrou) { vozMotivo = r.motivo || 'motor de voz não entrou'; dVoz = 0; vozArquivo = null; break; }
      dVoz = r.segundos;
      vozArquivo = arquivo;
      vozEngine = r.engine;
      const d2 = Math.max(SEGUNDOS_CARTOES[1], dVoz + 0.9);
      if (D1 + d2 + D3 <= MAX_SEGUNDOS + 0.001) break;
      // não cabe: encurta por regra, na proporção do que passou, e corta em
      // pontuação quando dá (nunca no meio de uma palavra)
      const orcamento = MAX_SEGUNDOS - D1 - D3 - 0.9;
      const palavrasFala = falaTexto.split(/\s+/).filter(Boolean);
      const fator = Math.max(0.35, (orcamento / dVoz) * 0.95);
      const manter = Math.max(4, Math.floor(palavrasFala.length * fator));
      if (manter >= palavrasFala.length) break;
      let curto = palavrasFala.slice(0, manter).join(' ');
      const ultimaVirgula = Math.max(curto.lastIndexOf(','), curto.lastIndexOf(';'), curto.lastIndexOf(':'));
      if (ultimaVirgula > curto.length * 0.6) curto = curto.slice(0, ultimaVirgula);
      falaTexto = curto.replace(/[\s,;:]+$/, '') + '.';
      falaEncurtada = true;
    }
  }

  const d2 = Math.max(SEGUNDOS_CARTOES[1], dVoz + 0.9);
  const segundosCartoes = [D1, d2, D3];
  const total = Number((D1 + d2 + D3).toFixed(2));
  const blocos = cartoes(entradaCorrigida, FMT.escala, segundosCartoes);
  if (total > MAX_SEGUNDOS + 0.001) throw new Error('passou de ' + MAX_SEGUNDOS + 's: ' + total);

  let imagem = entrada.imagem && existsSync(entrada.imagem) ? entrada.imagem : null;
  let logo = entrada.logo && existsSync(entrada.logo) ? entrada.logo : null;
  const fotoInfo = { url: String(entrada.foto_url || '').trim() || null, baixou: false, motivo: null, largura: null, altura: null, usada: false };
  const logoInfo = { url: String(entrada.logo_url || '').trim() || null, baixou: false, motivo: null, largura: null, altura: null, usada: false };
  if (!imagem && fotoInfo.url) {
    const baixada = baixarImagem(fotoInfo.url, id + '-foto');
    Object.assign(fotoInfo, { baixou: baixada.baixou, motivo: baixada.motivo, largura: baixada.largura, altura: baixada.altura });
    if (baixada.baixou) { imagem = baixada.arquivo; fotoInfo.usada = true; }
  }
  if (!logo && logoInfo.url) {
    const baixado = baixarImagem(logoInfo.url, id + '-logo');
    Object.assign(logoInfo, { baixou: baixado.baixou, motivo: baixado.motivo, largura: baixado.largura, altura: baixado.altura });
    if (baixado.baixou) { logo = baixado.arquivo; logoInfo.usada = true; }
  }
  const fundoGerado = !imagem;
  if (fundoGerado) imagem = fundoDoPedido(id);

  const cadeia = [];
  if (imagem) {
    cadeia.push(`[0:v]scale=${LARG}:${ALT}:force_original_aspect_ratio=increase,crop=${LARG}:${ALT},setsar=1,eq=brightness=0.04:saturation=1.25,gblur=sigma=2[bg]`);
  } else {
    cadeia.push(`color=c=0x141414:s=${LARG}x${ALT}:d=${total.toFixed(2)}:r=30[bg]`);
  }
  // véu escuro para o texto ficar legível sobre qualquer fundo
  cadeia.push(`[bg]drawbox=x=0:y=0:w=${LARG}:h=${ALT}:color=black@0.30:t=fill[veu]`);

  let base = 'veu';
  if (logo) {
    cadeia.push(`[1:v]scale=${FMT.logoLargura}:-1,format=rgba[lg]`);
    cadeia.push(`[${base}][lg]overlay=x=(W-w)/2:y=${FMT.logoY}:format=auto[comlogo]`);
    base = 'comlogo';
  }

  let t = 0;
  let n = 0;
  const filtros = [
    `drawtext=fontfile=${F}:text='A3':fontsize=${FMT.marcaFonte}:fontcolor=0xdedede:x=${FMT.marcaX}:y=${FMT.marcaY}`
  ];

  for (const b of blocos) {
    const alturaLinha = Math.round(b.tamanho * 1.28);
    const alturaNota = b.nota ? Math.round((b.notaTamanho || 40) * 1.3) * b.nota.length + 24 : 0;
    const alturaTotal = b.linhas.length * alturaLinha + alturaNota;
    let y = Math.round((ALT - alturaTotal) / 2);
    const ini = t;
    // 0,02 s de respiro: o cartão seguinte nunca acende no mesmo instante
    const fim = t + b.segundos - 0.02;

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

    t = t + b.segundos;
  }

  filtros.push('fade=t=in:st=0:d=0.4');
  filtros.push(`fade=t=out:st=${(total - 0.5).toFixed(2)}:d=0.5`);

  // ---- audio: trilha instrumental + voz (se houver motor e frase) + legenda ----
  const args = ['-y', '-hide_banner', '-loglevel', 'error'];
  if (imagem) {
    args.push('-loop', '1', '-t', total.toFixed(2), '-i', imagem);
  } else {
    args.push('-f', 'lavfi', '-i', `color=c=0x141414:s=${LARG}x${ALT}:d=${total.toFixed(2)}:r=30`);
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

    if (pede && vozArquivo) {
      const janela = { inicio: D1 + 0.15, fim: D1 + d2 - 0.15 };
      const r = sintetizar(falaTexto, join(TMP, 'voz-final.wav'), janela.fim - janela.inicio);
      if (r.entrou) {
        const idx = proximoIndice++;
        args.push('-i', join(TMP, 'voz-final.wav'));
        const atraso = Math.round(janela.inicio * 1000);
        cadeia.push(`[${idx}:a]aresample=44100,adelay=${atraso}|${atraso},volume=1.25[vz0]`);
        mixagens.push('[vz0]');
        voz.entrou = true;
        voz.partes = 1;
        voz.segundos = Number(r.segundos.toFixed(2));
        voz.engine = r.engine;
        voz.encurtada = falaEncurtada;
        voz.texto_falado = falaTexto;
        if (!opcoes.semLegenda) {
          const cartaoDoTrecho = (blocos[1] && blocos[1].linhas ? blocos[1].linhas.join(' ') : '') + ' ' + servico;
          const legendas = tempoLegenda(falaTexto, janela.inicio, r.segundos, cartaoDoTrecho);
          legendas.forEach((bl, i) => {
            const arquivo = join(TMP, `lg${i}.txt`);
            writeFileSync(arquivo, bl.texto, 'utf8');
            filtros.push(
              `drawtext=fontfile=${F}:textfile=${arquivo}:fontsize=${bl.tamanho}:fontcolor=0xffffff` +
              `:line_spacing=12` +
              `:box=1:boxcolor=black@0.58:boxborderw=22:x=(w-text_w)/2:y=${FMT.legendaY}` +
              `:enable='between(t,${bl.ini.toFixed(2)},${(bl.fim - 0.02).toFixed(2)})'`
            );
          });
          voz.legenda_blocos = legendas.length;
        }
      } else {
        voz.motivo = r.motivo || 'fala não coube na janela do cartão';
      }
    }

    if (mixagens.length > 1) {
      cadeia.push(`${mixagens.join('')}amix=inputs=${mixagens.length}:duration=first:dropout_transition=0:normalize=0[mix]`);
      cadeia.push(`[mix]alimiter=level_in=1:level_out=1:limit=0.89:level=0,afade=t=out:st=${(total - 0.9).toFixed(2)}:d=0.9[a]`);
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

  const saida = join(OUT_DIR, `${id}${FMT.sufixo}.mp4`);
  args.push(
    '-filter_complex', cadeia.join(';'),
    '-t', total.toFixed(2),
    '-r', '30',
    '-c:v', 'libx264', '-preset', 'veryfast', '-crf', '26',
    '-pix_fmt', 'yuv420p', '-movflags', '+faststart',
    saida
  );
  execFileSync('ffmpeg', args, { stdio: 'inherit' });

  const poster = join(OUT_DIR, `${id}${FMT.sufixo}.jpg`);
  execFileSync('ffmpeg', [
    '-y', '-hide_banner', '-loglevel', 'error',
    '-ss', '0.8', '-i', saida, '-frames:v', '1', '-q:v', '4', poster
  ], { stdio: 'inherit' });

  // duracao medida do proprio arquivo: fica no registro, nunca na tela
  const duracaoMedida = duracaoArquivo(saida);

  const bytes = statSync(saida).size;
  const hash = createHash('sha256').update(readFileSync(saida)).digest('hex').slice(0, 16);

  try { rmSync(TMP, { recursive: true, force: true }); } catch (e) {}

  return {
    id,
    tipo: 'promo-12s',
    formato: FMT.id,
    largura: LARG,
    altura: ALT,
    versao_tecnica: VERSAO_TECNICA,
    titulo: `${nome} — ${servico} (${cidade})`,
    origem: opcoes.origem || 'lote',
    entrada: { nome, servico, cidade, imagem: imagem || null, logo: logo || null, fala: falaEntrada || null, contato: entrada.contato || null, foto_url: entrada.foto_url || null, logo_url: entrada.logo_url || null },
    foto: fotoInfo,
    logo: logoInfo,
    fundo_gerado: Boolean(fundoGerado),
    entrada_hash: opcoes.hash || hashEntrada({ ...entradaCorrigida, imagem: imagem || entrada.imagem || null }),
    arquivo: `${BASE}/${id}${FMT.sufixo}.mp4`,
    poster: `${BASE}/${id}${FMT.sufixo}.jpg`,
    duracao_s: Number(total.toFixed(1)),
    duracao_medida_s: Number(duracaoMedida.toFixed(3)),
    contato: String(entrada.contato || '').trim() || null,
    contato_exemplo: Boolean(entrada.contato_exemplo),
    acentos_suspeitos: suspeitos,
    bytes,
    sha256_16: hash,
    tem_audio: !opcoes.semAudio,
    tem_voz: voz.entrou,
    tem_legenda: voz.legenda_blocos > 0,
    voz,
    tem_imagem: Boolean(imagem),
    tem_logo: Boolean(logo),
    gerado_em: new Date().toISOString(),
    tecnica: `promo ${FMT.rotulo}, até 12 s, trilha instrumental sintetizada em Node, voz sintetizada localmente (piper ou espeak-ng, sem API paga) quando o motor esta disponivel, fundo por imagem do lote ou gerado localmente, logo opcional, tipografia por ffmpeg; sem editor, sem imagem de terceiro`
  };
}

function principal() {
  const args = argumentos(process.argv.slice(2));

  let entradas = [];
  if (args.lote) {
    entradas = JSON.parse(readFileSync(args.lote, 'utf8'));
  } else {
    entradas = [{ nome: args.nome, servico: args.servico, cidade: args.cidade, imagem: args.imagem, logo: args.logo, fala: args.fala, contato: args.contato, foto_url: args['foto-url'], logo_url: args['logo-url'] }];
  }

  const registro = lerRegistro();
  const feitos = [];
  const origem = args.origem === 'formulario' ? 'formulario' : 'lote';
  const formatos = args.soQuadrado ? ['quadrado']
    : args.formato === 'vertical' ? ['vertical']
    : args.formato === 'quadrado' ? ['quadrado']
    : ['vertical', 'quadrado'];

  for (const e of entradas) {
    validarEntrada(e, origem === 'formulario');
    const id = 'promo-' + slug(e.nome);
    const existente = registro.videos.find(v => v.id === id);
    const arquivoExiste = existsSync(join(OUT_DIR, `${id}.mp4`));
    const imagemResolvida = (e.imagem && existsSync(e.imagem))
      ? e.imagem
      : (origem === 'formulario' ? join('promo', 'fundos', `${id}.jpg`) : null);
    const h = hashEntrada({ ...e, imagem: imagemResolvida });
    const mesmoConteudo = existente && existente.entrada_hash === h;
    if (args.soQuadrado) {
      // so o quadrado: o vertical existente fica exatamente como esta
      if (!existente) { console.log('sem vertical registrado, pulando: ' + id); continue; }
      if (!args.forcar && existente.quadrado && existente.quadrado.arquivo && existsSync(join(OUT_DIR, `${id}-quadrado.mp4`))) {
        console.log('ja tem quadrado: ' + id);
        feitos.push(existente);
        continue;
      }
      console.log('renderizando quadrado: ' + id);
      const q = renderizar(e, { semAudio: Boolean(args.semAudio), semVoz: Boolean(args.semVoz), semLegenda: Boolean(args.semLegenda), origem, hash: h, formato: 'quadrado' });
      const v = { ...existente,
        quadrado: { arquivo: q.arquivo, poster: q.poster, largura: q.largura, altura: q.altura, bytes: q.bytes,
          duracao_medida_s: q.duracao_medida_s, sha256_16: q.sha256_16, tem_voz: q.tem_voz, tem_legenda: q.tem_legenda,
          voz: q.voz, gerado_em: q.gerado_em },
        formatos: ['vertical', 'quadrado'] };
      registro.videos = registro.videos.filter(x => x.id !== v.id);
      registro.videos.push(v);
      feitos.push(v);
      console.log(`ok quadrado ${id}: ${q.bytes} bytes, ${q.duracao_medida_s}s, voz=${q.tem_voz}`);
      continue;
    }
    const quadradoExiste = Boolean(existente && existente.quadrado && existente.quadrado.arquivo
      && existsSync(join(OUT_DIR, `${id}-quadrado.mp4`)));
    const faltaQuadrado = formatos.includes('quadrado') && !quadradoExiste;
    if (!args.forcar && existente && existente.versao_tecnica === VERSAO_TECNICA && arquivoExiste && mesmoConteudo && !faltaQuadrado) {
      console.log('ja existe (mesma entrada, mesmo arquivo): ' + id);
      feitos.push(existente);
      continue;
    }
    console.log('renderizando: ' + id + (faltaQuadrado && !args.forcar ? ' (falta o quadrado)' : ''));
    const inicioRender = Date.now();
    const comum = { semAudio: Boolean(args.semAudio), semVoz: Boolean(args.semVoz), semLegenda: Boolean(args.semLegenda), origem, hash: h };
    const v = renderizar(e, { ...comum, formato: 'vertical' });
    v.render_segundos = Number(((Date.now() - inicioRender) / 1000).toFixed(1));
    if (formatos.includes('quadrado')) {
      console.log('renderizando quadrado: ' + id);
      const q = renderizar(e, { ...comum, formato: 'quadrado' });
      v.quadrado = {
        arquivo: q.arquivo, poster: q.poster, largura: q.largura, altura: q.altura,
        bytes: q.bytes, duracao_medida_s: q.duracao_medida_s, sha256_16: q.sha256_16,
        tem_voz: q.tem_voz, tem_legenda: q.tem_legenda, gerado_em: q.gerado_em
      };
      v.formatos = ['vertical', 'quadrado'];
    } else if (existente && existente.quadrado) {
      v.quadrado = existente.quadrado;
      v.formatos = ['vertical', 'quadrado'];
    } else {
      v.formatos = ['vertical'];
    }
    registro.videos = registro.videos.filter(x => x.id !== v.id);
    registro.videos.push(v);
    feitos.push(v);
    console.log(`ok ${v.id}: ${v.duracao_s}s, ${v.bytes} bytes, audio=${v.tem_audio}, voz=${v.tem_voz}${v.voz.entrou ? ' (' + v.voz.engine + ', ' + v.voz.segundos + 's)' : (v.voz.pedida ? ' (fora: ' + v.voz.motivo + ')' : '')}, imagem=${v.tem_imagem}, logo=${v.tem_logo}, formatos=${v.formatos.join('+')}`);
  }

  if (!args.semRegistrar) {
    registro.atualizado_em = new Date().toISOString();
    // sem corte: o registro e a prova do que foi publicado. Cortar apagava peca
    // antiga do registro mantendo o arquivo, e o numero de pecas caia sozinho.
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
