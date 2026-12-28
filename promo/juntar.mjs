#!/usr/bin/env node
// Junta dois videos.json sem perder entrada nenhuma.
// Uso: node promo/juntar.mjs <json de main> <json nosso> <arquivo de saida>
// Une por id: mantem a ordem do de main e acrescenta o que so existe no nosso;
// quando o mesmo id aparece nos dois, vale o nosso (mais recente).
import { readFileSync, writeFileSync } from 'node:fs';

const [arquivoDeles, arquivoNosso, arquivoSaida] = process.argv.slice(2);
if (!arquivoDeles || !arquivoNosso || !arquivoSaida) {
  console.error('uso: node promo/juntar.mjs <json de main> <json nosso> <saida>');
  process.exit(2);
}
function ler(caminho) {
  try {
    const j = JSON.parse(readFileSync(caminho, 'utf8'));
    if (!Array.isArray(j.videos)) return { videos: [] };
    return j;
  } catch {
    return { videos: [] };
  }
}
const deles = ler(arquivoDeles);
const nosso = ler(arquivoNosso);
const porId = new Map();
for (const v of deles.videos) porId.set(v.id, v);
for (const v of nosso.videos) {
  const antigo = porId.get(v.id);
  porId.set(v.id, antigo ? { ...antigo, ...v } : v);
}
const videos = [...porId.values()];
const saida = { ...deles, ...nosso, videos, atualizado_em: new Date().toISOString() };
writeFileSync(arquivoSaida, JSON.stringify(saida, null, 2) + '\n');
console.log(`juntado: ${deles.videos.length} de main + ${nosso.videos.length} nossos = ${videos.length} entradas`);
