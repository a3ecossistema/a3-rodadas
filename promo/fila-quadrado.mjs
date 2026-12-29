#!/usr/bin/env node
// Monta a fila de pecas antigas que ainda nao tem o formato quadrado.
// Le o registro publicado e escreve um lote para o build.mjs --so-quadrado.
// Uso: node promo/fila-quadrado.mjs [limite]   (padrao 9, maximo 30)
import { readFileSync, writeFileSync, existsSync } from 'node:fs';

const limite = Math.max(1, Math.min(30, Number(process.argv[2] || 9)));
const REGISTRO = process.env.A3_REGISTRO || 'app/video/videos.json';
const SAIDA = process.env.A3_FILA || '/tmp/fila-quadrado.json';
const OUT = process.env.A3_OUT_DIR || 'app/video';

let registro = { videos: [] };
try { registro = JSON.parse(readFileSync(REGISTRO, 'utf8')); } catch (e) {
  console.error('nao consegui ler ' + REGISTRO + ': ' + e.message);
  process.exit(1);
}

const fila = [];
const faltando = [];
for (const v of registro.videos) {
  const jaTem = v.quadrado && v.quadrado.arquivo && existsSync(`${OUT}/${v.id}-quadrado.mp4`);
  if (jaTem) continue;
  const e = v.entrada || {};
  if (!e.nome || !e.servico || !e.cidade) { faltando.push(v.id + ' (entrada incompleta)'); continue; }
  const item = {
    nome: e.nome, servico: e.servico, cidade: e.cidade,
    fala: e.fala || null, contato: v.contato || e.contato || null,
    foto_url: e.foto_url || null, logo_url: e.logo_url || null
  };
  if (e.imagem && existsSync(e.imagem)) item.imagem = e.imagem;
  if (e.logo && existsSync(e.logo)) item.logo = e.logo;
  fila.push(item);
  if (fila.length >= limite) break;
}

writeFileSync(SAIDA, JSON.stringify(fila, null, 2) + '\n', 'utf8');
console.log(`fila do quadrado: ${fila.length} pecas (limite ${limite})`);
for (const f of fila) console.log(' - ' + f.nome);
if (faltando.length) console.log('sem dados para renderizar: ' + faltando.join(', '));
const restantes = registro.videos.filter(v => !(v.quadrado && v.quadrado.arquivo)).length - fila.length;
console.log(`restantes depois deste lote: ${Math.max(0, restantes)}`);
