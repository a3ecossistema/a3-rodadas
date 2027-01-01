#!/usr/bin/env node
/**
 * promo/refazer.mjs — monta o lote das peças que estão numa versão técnica
 * antiga do gerador, para o build.mjs refazer.
 *
 * Uso:
 *   node promo/refazer.mjs 8                 # até 8 peças, das mais antigas para as mais novas
 *   node promo/refazer.mjs 2 id1,id2         # só as peças pedidas
 *
 * Escreve /tmp/fila-refazer.json (ou A3_FILA) e imprime os ids escolhidos.
 * Não renderiza nada: quem renderiza é o build.mjs --lote.
 */
import { readFileSync, writeFileSync } from 'node:fs';

const limite = Math.max(1, Math.min(60, Number(process.argv[2] || 8)));
const pedidos = String(process.argv[3] || '').split(',').map((s) => s.trim()).filter(Boolean);
const REGISTRO = process.env.A3_REGISTRO || 'app/video/videos.json';
const SAIDA = process.env.A3_FILA || '/tmp/fila-refazer.json';

// versão que o gerador grava hoje: lida do próprio build.mjs, sem duplicar número
let VERSAO_ATUAL = 0;
try {
  const fonte = readFileSync('promo/build.mjs', 'utf8');
  const m = fonte.match(/const VERSAO_TECNICA = (\d+);/);
  if (m) VERSAO_ATUAL = Number(m[1]);
} catch (e) {
  console.error('não consegui ler promo/build.mjs: ' + e.message);
  process.exit(1);
}

let registro = { videos: [] };
try {
  registro = JSON.parse(readFileSync(REGISTRO, 'utf8'));
} catch (e) {
  console.error('não consegui ler ' + REGISTRO + ': ' + e.message);
  process.exit(1);
}

const candidatas = [];
for (const v of registro.videos || []) {
  if (!v || !v.entrada || !v.id || !v.arquivo) continue;
  if (!String(v.id).startsWith('promo-')) continue;
  if (Number(v.versao_tecnica || 0) >= VERSAO_ATUAL) continue;
  candidatas.push(v);
}

let escolhidas;
if (pedidos.length) {
  escolhidas = pedidos
    .map((id) => candidatas.find((v) => v.id === id))
    .filter(Boolean);
} else {
  escolhidas = candidatas
    .slice()
    .sort((a, b) => String(a.gerado_em || '').localeCompare(String(b.gerado_em || '')))
    .slice(0, limite);
}

if (!escolhidas.length) {
  console.log('nenhuma peça em versão antiga (versão atual ' + VERSAO_ATUAL + ')');
  writeFileSync(SAIDA, JSON.stringify([], null, 1));
  process.exit(0);
}

const lote = escolhidas.map((v) => {
  const e = v.entrada || {};
  const item = {
    nome: e.nome || v.titulo || v.id,
    servico: e.servico || '',
    cidade: e.cidade || '',
    fala: e.fala || ''
  };
  if (e.contato) item.contato = e.contato;
  if (e.imagem) item.imagem = e.imagem;
  if (e.logo) item.logo = e.logo;
  if (e.foto_url) item.foto_url = e.foto_url;
  if (e.logo_url) item.logo_url = e.logo_url;
  return item;
});

writeFileSync(SAIDA, JSON.stringify(lote, null, 1));
console.log('refazer: ' + escolhidas.length + ' peça(s) da versão antiga para a ' + VERSAO_ATUAL);
for (const v of escolhidas) console.log('  ' + v.id + ' (versão ' + (v.versao_tecnica || '?') + ')');
