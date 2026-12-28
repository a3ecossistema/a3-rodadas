/**
 * promo/trilha.mjs — trilha instrumental gerada localmente, sem serviço pago.
 *
 * Sintetiza um WAV (44,1 kHz, 16 bits, estéreo) com progressão Am–F–C–G,
 * pad suave, arpejo dedilhado e um shaker leve. Zero API, zero crédito.
 */
import { writeFileSync } from 'node:fs';

const SR = 44100;

function nota(n) {
  // nome -> frequência (temperamento igual, A4 = 440)
  const mapa = { C: 0, 'C#': 1, D: 2, 'D#': 3, E: 4, F: 5, 'F#': 6, G: 7, 'G#': 8, A: 9, 'A#': 10, B: 11 };
  const m = /^([A-G]#?)(-?\d)$/.exec(n);
  if (!m) throw new Error('nota invalida: ' + n);
  const semi = mapa[m[1]] + (Number(m[2]) - 4) * 12 - 9;
  return 440 * Math.pow(2, semi / 12);
}

export function gerarTrilha(segundos, saida) {
  const n = Math.round(SR * segundos);
  const esq = new Float64Array(n);
  const dir = new Float64Array(n);

  const progressao = [
    ['A2', 'A3', 'C4', 'E4'],
    ['F2', 'F3', 'A3', 'C4'],
    ['C3', 'C4', 'E4', 'G4'],
    ['G2', 'G3', 'B3', 'D4']
  ];
  const compasso = segundos / progressao.length;

  // pad: senoides com ataque e queda longos
  for (let c = 0; c < progressao.length; c++) {
    const ini = Math.round(c * compasso * SR);
    const fim = Math.min(n, Math.round((c + 1) * compasso * SR));
    for (const nomeNota of progressao[c]) {
      const f = nota(nomeNota);
      for (let i = ini; i < fim; i++) {
        const t = (i - ini) / SR;
        const dur = (fim - ini) / SR;
        const env = Math.min(1, t / 0.35) * Math.min(1, Math.max(0, (dur - t) / 0.5));
        const v = Math.sin(2 * Math.PI * f * t) * 0.055
          + Math.sin(2 * Math.PI * f * 1.003 * t) * 0.03
          + Math.sin(2 * Math.PI * f * 2 * t) * 0.012;
        esq[i] += v * env;
        dir[i] += v * env;
      }
    }
  }

  // arpejo: colcheias dedilhadas, uma oitava acima do acorde
  const passo = 0.3;
  let k = 0;
  for (let t0 = 0.15; t0 < segundos - 0.4; t0 += passo) {
    const c = Math.min(progressao.length - 1, Math.floor(t0 / compasso));
    const acorde = progressao[c];
    const nomeNota = acorde[1 + (k % 3)];
    const f = nota(nomeNota) * 2;
    const ini = Math.round(t0 * SR);
    const dur = Math.round(0.55 * SR);
    for (let j = 0; j < dur && ini + j < n; j++) {
      const t = j / SR;
      const env = Math.exp(-6 * t) * Math.min(1, t / 0.006);
      const v = (Math.sin(2 * Math.PI * f * t) * 0.075 + Math.sin(2 * Math.PI * f * 2 * t) * 0.02) * env;
      const pan = k % 2 === 0 ? 0.85 : 1.15;
      esq[ini + j] += v * (2 - pan);
      dir[ini + j] += v * pan;
    }
    k += 1;
  }

  // shaker leve nas contratempos
  let semente = 1234567;
  const rnd = () => ((semente = (semente * 1103515245 + 12345) & 0x7fffffff) / 0x7fffffff) * 2 - 1;
  for (let t0 = 0.3; t0 < segundos - 0.3; t0 += 0.6) {
    const ini = Math.round(t0 * SR);
    const dur = Math.round(0.06 * SR);
    let anterior = 0;
    for (let j = 0; j < dur && ini + j < n; j++) {
      const branco = rnd();
      const alta = branco - anterior; // passa-alta simples
      anterior = branco;
      const env = Math.exp(-45 * (j / SR));
      const v = alta * 0.012 * env;
      esq[ini + j] += v;
      dir[ini + j] += v * 0.9;
    }
  }

  // fades globais e normalização
  const fadeIn = 0.4 * SR;
  const fadeOut = 0.8 * SR;
  let pico = 0;
  for (let i = 0; i < n; i++) {
    const gi = i < fadeIn ? i / fadeIn : 1;
    const gf = i > n - fadeOut ? Math.max(0, (n - i) / fadeOut) : 1;
    esq[i] *= gi * gf;
    dir[i] *= gi * gf;
    pico = Math.max(pico, Math.abs(esq[i]), Math.abs(dir[i]));
  }
  const ganho = pico > 0 ? 0.62 / pico : 1;

  const bytes = Buffer.alloc(44 + n * 4);
  bytes.write('RIFF', 0);
  bytes.writeUInt32LE(36 + n * 4, 4);
  bytes.write('WAVE', 8);
  bytes.write('fmt ', 12);
  bytes.writeUInt32LE(16, 16);
  bytes.writeUInt16LE(1, 20);
  bytes.writeUInt16LE(2, 22);
  bytes.writeUInt32LE(SR, 24);
  bytes.writeUInt32LE(SR * 4, 28);
  bytes.writeUInt16LE(4, 32);
  bytes.writeUInt16LE(16, 34);
  bytes.write('data', 36);
  bytes.writeUInt32LE(n * 4, 40);
  for (let i = 0; i < n; i++) {
    const l = Math.max(-1, Math.min(1, esq[i] * ganho));
    const r = Math.max(-1, Math.min(1, dir[i] * ganho));
    bytes.writeInt16LE(Math.round(l * 32767), 44 + i * 4);
    bytes.writeInt16LE(Math.round(r * 32767), 46 + i * 4);
  }
  writeFileSync(saida, bytes);
  return { segundos, bytes: bytes.length, pico: Number((pico * ganho).toFixed(3)) };
}

if (process.argv[1] && process.argv[1].endsWith('trilha.mjs')) {
  const [, , seg, out] = process.argv;
  console.log(JSON.stringify(gerarTrilha(Number(seg || 12), out || '/tmp/trilha.wav')));
}
