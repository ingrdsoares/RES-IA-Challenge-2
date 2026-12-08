// Capturas da apresentação para revisão visual.
// Uso: node scripts/pages/capturas.mjs [pasta-de-saida] [slides, ex.: 1,11]
import { mkdir } from 'node:fs/promises';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { servir } from './servir.mjs';
import { abrirNavegador } from './playwright.mjs';

const saida = process.argv[2] ?? join(tmpdir(), 'capturas-apresentacao');
const filtro = process.argv[3] ? new Set(process.argv[3].split(',').map(Number)) : null;
await mkdir(saida, { recursive: true });
const servidor = await servir();
const navegador = await abrirNavegador();
try {
  const p = await navegador.newPage({ viewport: { width: 1920, height: 1080 } });
  await p.goto(servidor.url + 'apresentacao/#1');
  await p.waitForFunction(() => document.documentElement.classList.contains('deck-pronto'));
  await p.evaluate(() => document.fonts.ready);
  const total = await p.$$eval('.slide', (s) => s.length);
  for (let n = 1; n <= total; n++) {
    if (filtro && !filtro.has(n)) continue;
    await p.evaluate((h) => { location.hash = h; }, '#' + n);
    await p.waitForTimeout(600);
    await p.screenshot({ path: join(saida, `slide-${String(n).padStart(2, '0')}.png`) });
  }
  const m = await navegador.newPage({ viewport: { width: 390, height: 844 } });
  await m.goto(servidor.url + 'apresentacao/#11');
  await m.waitForFunction(() => document.documentElement.classList.contains('deck-pronto'));
  await m.waitForTimeout(600);
  await m.screenshot({ path: join(saida, 'slide-11-390.png') });
  console.log(saida);
} finally {
  await navegador.close();
  await servidor.fechar();
}
