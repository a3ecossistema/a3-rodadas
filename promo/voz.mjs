/**
 * promo/voz.mjs — voz sintetizada localmente, sem serviço pago e sem crédito.
 *
 * Cadeia de motores, do melhor para o mais simples:
 *   1. piper    (binário + modelo pt_BR baixados na própria execução; PIPER_BIN e PIPER_MODEL)
 *   2. espeak-ng (apt, voz pt-br; robótica, mas fala)
 *   3. nenhum   -> devolve null e a peça sai só com a trilha, registrando o motivo
 *
 * A fala é ajustada para caber na janela do cartão, acelerando em vez de cortar.
 */
import { execFileSync, spawnSync } from 'node:child_process';
import { existsSync, statSync } from 'node:fs';
import { dirname, join } from 'node:path';

function temBinario(caminho) {
  if (!caminho) return false;
  try { return existsSync(caminho) && statSync(caminho).size > 0; } catch (e) { return false; }
}

function duracao(arquivo) {
  const r = spawnSync('ffprobe', [
    '-v', 'error', '-show_entries', 'format=duration', '-of', 'default=nw=1:nk=1', arquivo
  ], { encoding: 'utf8' });
  const d = Number(String(r.stdout || '').trim());
  return Number.isFinite(d) && d > 0 ? d : 0;
}

export function motores() {
  const lista = [];
  const bin = process.env.PIPER_BIN;
  const modelo = process.env.PIPER_MODEL;
  if (temBinario(bin) && temBinario(modelo)) lista.push('piper');
  const esp = spawnSync('sh', ['-c', 'command -v espeak-ng || command -v espeak'], { encoding: 'utf8' });
  if (String(esp.stdout || '').trim()) lista.push('espeak');
  return lista;
}

function falarPiper(texto, saida, ajuste) {
  const bin = process.env.PIPER_BIN;
  const modelo = process.env.PIPER_MODEL;
  const dir = dirname(bin);
  const dados = process.env.PIPER_ESPEAK_DATA || join(dir, 'espeak-ng-data');
  const env = { ...process.env };
  if (existsSync(dados)) env.ESPEAK_DATA_PATH = dir;
  const args = ['--model', modelo, '--output_file', saida];
  if (existsSync(dados)) args.push('--espeak_data', dados);
  if (ajuste && ajuste !== 1) args.push('--length_scale', ajuste.toFixed(3));
  const r = spawnSync(bin, args, { input: texto + '\n', encoding: 'utf8', env });
  if (r.status !== 0) throw new Error('piper falhou: ' + String(r.stderr || '').slice(0, 200));
  return saida;
}

function falarEspeak(texto, saida, ajuste) {
  const bin = String(spawnSync('sh', ['-c', 'command -v espeak-ng || command -v espeak'], { encoding: 'utf8' }).stdout || '').trim();
  const velocidade = Math.round(160 * (ajuste || 1));
  const args = ['-v', 'pt-br', '-s', String(Math.min(320, Math.max(90, velocidade))), '-p', '42', '-a', '175', '-w', saida, texto];
  const r = spawnSync(bin, args, { encoding: 'utf8' });
  if (r.status !== 0) throw new Error('espeak falhou: ' + String(r.stderr || '').slice(0, 200));
  return saida;
}

/**
 * Sintetiza `texto` para `saida` cabendo em `janela` segundos.
 * Devolve { entrou, engine, segundos, motivo }.
 */
export function sintetizar(texto, saida, janela) {
  const disponiveis = motores();
  if (!disponiveis.length) {
    return { entrou: false, engine: null, segundos: 0, motivo: 'nenhum motor de voz instalado nesta execucao' };
  }
  const falhas = [];
  for (const engine of disponiveis) {
    const falar = engine === 'piper' ? falarPiper : falarEspeak;
    let ajuste = 1;
    for (let tentativa = 0; tentativa < 3; tentativa++) {
      try {
        falar(texto, saida, ajuste);
        const d = duracao(saida);
        if (!d) throw new Error('audio vazio');
        if (d <= janela) {
          return { entrou: true, engine, segundos: Number(d.toFixed(2)), motivo: falhas.length ? falhas.join(' | ') : null, ajuste };
        }
        ajuste = Math.max(0.55, ajuste * (d / janela) * 0.96);
        if (tentativa === 2) falhas.push(`${engine}: fala de ${d.toFixed(2)}s nao coube em ${janela.toFixed(2)}s`);
      } catch (e) {
        falhas.push(`${engine}: ${String(e.message).slice(0, 160)}`);
        break;
      }
    }
  }
  return { entrou: false, engine: disponiveis[0], segundos: 0, motivo: falhas.join(' | ') || 'falha ao sintetizar' };
}

export function dividirFala(fala) {
  const t = String(fala || '').trim();
  if (!t) return [];
  const partes = t.split(/(?<=[.!?])\s+/).filter(Boolean);
  if (partes.length <= 2) return partes;
  return [partes[0], partes.slice(1).join(' ')];
}
