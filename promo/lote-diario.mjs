#!/usr/bin/env node
// Monta o lote de exemplo do dia: uma peça por segmento, variando a cada dia.
// Uso: node promo/lote-diario.mjs <arquivo de saida> [AAAA-MM-DD]
// As peças saem marcadas como exemplo (contato_exemplo: true) e origem "lote".
import { readFileSync, writeFileSync } from 'node:fs';

const [saida = '/tmp/lote-do-dia.json', dataArg] = process.argv.slice(2);
const dia = dataArg || new Date().toISOString().slice(0, 10);
const dias = Math.floor(Date.parse(dia + 'T00:00:00Z') / 86400000);

const fonte = JSON.parse(readFileSync(new URL('./segmentos.json', import.meta.url), 'utf8'));
const cidades = (fonte.cidades && fonte.cidades.length) ? fonte.cidades : [fonte.cidade || 'Osasco'];
// a cidade acompanha a variante: a mesma peca sai sempre na mesma cidade,
// e o lote do dia ja mostra cidades diferentes entre os segmentos.
const cidadeDa = (i, idx) => cidades[idx % cidades.length];

const lote = [];
for (const [i, seg] of (fonte.segmentos || []).entries()) {
  const variantes = seg.variantes || [];
  if (!variantes.length) continue;
  const indice = (dias + i) % variantes.length;
  const escolhida = variantes[indice];
  lote.push({
    nome: escolhida.nome,
    servico: escolhida.servico,
    cidade: cidadeDa(i, indice),
    cidade_exemplo: true,
    exemplo: true,
    fala: escolhida.fala,
    contato: escolhida.contato,
    contato_exemplo: true,
    segmento: seg.segmento,
  });
}

writeFileSync(saida, JSON.stringify(lote, null, 2) + '\n', 'utf8');
console.log(`lote do dia ${dia}: ${lote.length} peças`);
for (const p of lote) console.log(`- ${p.segmento}: ${p.nome} — ${p.cidade} (${p.fala})`);
