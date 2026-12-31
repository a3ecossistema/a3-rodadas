#!/usr/bin/env node
/**
 * notificar.mjs — envia notificação de verdade quando existe artefato novo.
 *
 * Regras:
 *  - só envia quando aparece peça nova no registro ou proposta nova no histórico;
 *  - nada de notificação de rotina vazia: sem artefato novo, não envia e registra isso;
 *  - a chave privada VAPID vem do segredo VAPID_PRIVATE_KEY e nunca é escrita aqui;
 *  - inscrição que falha (permissão negada, aparelho desligado) não quebra o run:
 *    o código de resposta de cada envio fica em app/push/ultimo-envio.json.
 *
 * Inscrições: issues abertas com o título "Inscrição de notificação A3" e um bloco
 * JSON no corpo. O run lê as issues, junta as inscrições e tenta enviar para cada uma.
 */
import { writeFileSync, existsSync, readFileSync } from 'node:fs';

const REPO = process.env.GITHUB_REPOSITORY || 'a3ecossistema/a3-rodadas';
const TOKEN = process.env.GITHUB_TOKEN || '';
const PRIVADA = process.env.VAPID_PRIVATE_KEY || '';
const ASSUNTO = process.env.VAPID_SUBJECT || 'https://a3ecossistema.github.io/a3-rodadas/';
const SAIDA = 'app/push/ultimo-envio.json';

const agora = () => new Date().toISOString();

function lerJson(caminho, padrao) {
  try { return JSON.parse(readFileSync(caminho, 'utf8')); } catch (e) { return padrao; }
}

function pecasNovas() {
  const reg = lerJson('app/video/videos.json', { videos: [] });
  const anterior = lerJson(SAIDA, {});
  const visto = new Set(anterior.pecas_vistas || []);
  const novas = (reg.videos || []).filter((v) => v.id && !visto.has(v.id));
  return { novas, todos: (reg.videos || []).map((v) => v.id).filter(Boolean) };
}

function propostasNovas() {
  const reg = lerJson('app/propostas.json', { propostas: [] });
  const anterior = lerJson(SAIDA, {});
  const visto = new Set(anterior.propostas_vistas || []);
  const novas = (reg.propostas || []).filter((p) => p.id && !visto.has(p.id));
  return { novas, todos: (reg.propostas || []).map((p) => p.id).filter(Boolean) };
}

async function inscricoesDasIssues() {
  if (!TOKEN) return [];
  try {
    const r = await fetch(`https://api.github.com/repos/${REPO}/issues?state=open&per_page=50`, {
      headers: { Authorization: `Bearer ${TOKEN}`, Accept: 'application/vnd.github+json', 'User-Agent': 'a3-push' },
    });
    if (!r.ok) return [];
    const issues = await r.json();
    const lista = [];
    for (const i of issues) {
      if (!/inscri[cç][aã]o de notifica[cç][aã]o/i.test(i.title || '')) continue;
      const m = String(i.body || '').match(/```json\s*([\s\S]*?)```/);
      if (!m) continue;
      try {
        const dados = JSON.parse(m[1]);
        if (dados && dados.endpoint && dados.keys) lista.push({ numero: i.number, ...dados });
      } catch (e) { /* inscrição ilegível não derruba o envio das outras */ }
    }
    return lista;
  } catch (e) {
    return [];
  }
}

function corpo(titulo, texto) {
  return JSON.stringify({ title: titulo, body: texto, tag: 'a3-novo', url: './index.html' });
}

async function enviar(webpush, inscricao, titulo, texto) {
  try {
    const r = await webpush.sendNotification(inscricao, corpo(titulo, texto));
    return { numero: inscricao.numero || null, status: r.statusCode, ok: r.statusCode >= 200 && r.statusCode < 300 };
  } catch (e) {
    return { numero: inscricao.numero || null, status: e.statusCode || null, ok: false, erro: (e.body || e.message || '').toString().slice(0, 200) };
  }
}

async function main() {
  const estado = lerJson(SAIDA, {});
  const p = pecasNovas();
  const q = propostasNovas();
  const inscricoes = await inscricoesDasIssues();
  const registro = {
    gerado_em: agora(),
    inscricoes_encontradas: inscricoes.length,
    pecas_novas: p.novas.map((v) => v.id),
    propostas_novas: q.novas.map((x) => x.id),
    pecas_vistas: p.todos,
    propostas_vistas: q.todos,
    envios: [],
    resultado: '',
  };

  const temNovidade = p.novas.length > 0 || q.novas.length > 0;
  if (!temNovidade) {
    registro.resultado = 'sem artefato novo: nada enviado';
    writeFileSync(SAIDA, JSON.stringify(registro, null, 1) + '\n');
    console.log(registro.resultado);
    return;
  }
  if (!inscricoes.length) {
    registro.resultado = 'artefato novo, mas nenhuma inscricao registrada: nada enviado';
    writeFileSync(SAIDA, JSON.stringify(registro, null, 1) + '\n');
    console.log(registro.resultado);
    return;
  }
  if (!PRIVADA) {
    registro.resultado = 'artefato novo e inscricao presente, mas sem VAPID_PRIVATE_KEY no ambiente: nada enviado';
    writeFileSync(SAIDA, JSON.stringify(registro, null, 1) + '\n');
    console.log(registro.resultado);
    return;
  }

  let webpush;
  try {
    webpush = (await import('web-push')).default;
  } catch (e) {
    registro.resultado = 'web-push nao instalado no run: nada enviado';
    writeFileSync(SAIDA, JSON.stringify(registro, null, 1) + '\n');
    console.log(registro.resultado);
    return;
  }
  const vapid = JSON.parse(readFileSync('app/push/vapid.json', 'utf8'));
  webpush.setVapidDetails(ASSUNTO, vapid.publica, PRIVADA);

  const partes = [];
  if (p.novas.length) partes.push(`${p.novas.length} peça(s) nova(s): ${p.novas.slice(0, 2).map((v) => (v.entrada && v.entrada.nome) || v.id).join(', ')}`);
  if (q.novas.length) partes.push(`${q.novas.length} proposta(s) gerada(s): ${q.novas.slice(0, 2).map((x) => x.nome || x.id).join(', ')}`);
  const titulo = 'A3 · artefato novo';
  const texto = partes.join(' · ').slice(0, 180);

  for (const inscricao of inscricoes) {
    registro.envios.push(await enviar(webpush, inscricao, titulo, texto));
  }
  registro.titulo = titulo;
  registro.texto = texto;
  registro.resultado = registro.envios.map((e) => `inscricao ${e.numero}: HTTP ${e.status}${e.ok ? '' : ' (falhou)'}`).join('; ');
  writeFileSync(SAIDA, JSON.stringify(registro, null, 1) + '\n');
  console.log(registro.resultado);
}

main().catch((e) => {
  const registro = { gerado_em: agora(), resultado: 'erro no passo de notificacao: ' + String(e.message || e).slice(0, 200), envios: [] };
  try { writeFileSync(SAIDA, JSON.stringify(registro, null, 1) + '\n'); } catch (e2) {}
  console.log(registro.resultado);
});
