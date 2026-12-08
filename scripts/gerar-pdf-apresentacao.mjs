// Gera o PDF da apresentação a partir de docs/apresentacao/.
// Uso: node scripts/gerar-pdf-apresentacao.mjs [--permitir-provisorio] [saida.pdf]
// Sem a flag, recusa enquanto docs/assets/metricas.js tiver provisorio: true.
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import vm from 'node:vm';
import { servir } from './pages/servir.mjs';
import { abrirNavegador } from './pages/playwright.mjs';

const args = process.argv.slice(2);
const permitir = args.includes('--permitir-provisorio');
const saida = args.find((a) => !a.startsWith('--'))
  ?? fileURLToPath(new URL('../docs/apresentacao/socio-digital-apresentacao.pdf', import.meta.url));

const contexto = { window: {} };
vm.runInNewContext(readFileSync(new URL('../docs/assets/metricas.js', import.meta.url), 'utf8'), contexto);
if (contexto.window.METRICAS?.provisorio && !permitir) {
  console.error('Números provisórios: atualize docs/assets/metricas.js antes de gerar o PDF.');
  process.exit(1);
}

const servidor = await servir();
const navegador = await abrirNavegador();
try {
  const pagina = await navegador.newPage({ viewport: { width: 1600, height: 900 } });
  await pagina.goto(servidor.url + 'apresentacao/');
  await pagina.waitForFunction(() => document.documentElement.classList.contains('deck-pronto'));
  await pagina.evaluate(() => document.fonts.ready);
  await pagina.evaluate(() => Promise.all([...document.images].map((i) => (i.complete ? null : new Promise((ok) => { i.onload = i.onerror = ok; })))));
  await pagina.emulateMedia({ media: 'print' });
  await pagina.pdf({ path: saida, width: '1600px', height: '900px', printBackground: true, preferCSSPageSize: true });
  console.log(saida);
} finally {
  await navegador.close();
  await servidor.fechar();
}
