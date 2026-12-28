/**
 * promo/fundo.mjs — fundo vertical gerado localmente (sem imagem de terceiro).
 *
 * Escreve um PPM 1080x1920 com gradiente diagonal, brilho radial e faixas
 * discretas, e converte em JPG com o ffmpeg que já está no runner.
 */
import { writeFileSync, existsSync, mkdirSync } from 'node:fs';
import { execFileSync } from 'node:child_process';
import { dirname } from 'node:path';

const L = 1080;
const A = 1920;

function hex(c) {
  const s = c.replace('#', '');
  return [parseInt(s.slice(0, 2), 16), parseInt(s.slice(2, 4), 16), parseInt(s.slice(4, 6), 16)];
}

export function gerarFundo({ arquivo, cor1, cor2, cor3, semente = 7 }) {
  const a = hex(cor1);
  const b = hex(cor2);
  const brilho = hex(cor3 || cor1);
  const buf = Buffer.alloc(L * A * 3);
  let s = semente >>> 0;
  const rnd = () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);

  const focoX = 0.25 + rnd() * 0.5;
  const focoY = 0.12 + rnd() * 0.25;
  const inclinacao = (rnd() - 0.5) * 0.5;

  for (let y = 0; y < A; y++) {
    const fy = y / A;
    for (let x = 0; x < L; x++) {
      const fx = x / L;
      // gradiente diagonal
      const t = Math.min(1, Math.max(0, (fy * 0.85 + fx * 0.15) + inclinacao * (fx - 0.5)));
      let r = a[0] + (b[0] - a[0]) * t;
      let g = a[1] + (b[1] - a[1]) * t;
      let bl = a[2] + (b[2] - a[2]) * t;
      // brilho radial suave no alto
      const dx = (fx - focoX) * 1.6;
      const dy = fy - focoY;
      const d = Math.sqrt(dx * dx + dy * dy);
      const halo = Math.max(0, 1 - d / 0.55) ** 2 * 0.55;
      r += (brilho[0] - r) * halo;
      g += (brilho[1] - g) * halo;
      bl += (brilho[2] - bl) * halo;
      // faixas diagonais muito discretas
      const faixa = Math.sin((x * 0.02 + y * 0.008) + semente) * 3.5;
      r += faixa; g += faixa; bl += faixa;
      // grão fino
      const grao = (rnd() - 0.5) * 5;
      const i = (y * L + x) * 3;
      buf[i] = Math.max(0, Math.min(255, Math.round(r + grao)));
      buf[i + 1] = Math.max(0, Math.min(255, Math.round(g + grao)));
      buf[i + 2] = Math.max(0, Math.min(255, Math.round(bl + grao)));
    }
  }

  mkdirSync(dirname(arquivo), { recursive: true });
  const ppm = arquivo.replace(/\.jpg$/, '.ppm');
  const cabecalho = Buffer.from(`P6\n${L} ${A}\n255\n`, 'ascii');
  writeFileSync(ppm, Buffer.concat([cabecalho, buf]));
  execFileSync('ffmpeg', ['-y', '-hide_banner', '-loglevel', 'error', '-i', ppm, '-q:v', '3', arquivo]);
  try { execFileSync('rm', ['-f', ppm]); } catch (e) {}
  return { arquivo, bytes: existsSync(arquivo) ? Buffer.byteLength('') : 0 };
}

if (process.argv[1] && process.argv[1].endsWith('fundo.mjs')) {
  const [, , arquivo, cor1, cor2, cor3, semente] = process.argv;
  console.log(JSON.stringify(gerarFundo({ arquivo, cor1, cor2, cor3, semente: Number(semente || 7) })));
}
