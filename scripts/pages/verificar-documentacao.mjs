// Verifica a documentação Docsify em /documentacao/. Uso: node scripts/pages/verificar-documentacao.mjs
import { servir } from './servir.mjs';
import { abrirNavegador } from './playwright.mjs';

let falhas = 0;
function checar(nome, ok, detalhe = '') {
  console.log(`${ok ? 'OK  ' : 'FALHA'} ${nome}${ok ? '' : ' ' + detalhe}`);
  if (!ok) falhas++;
}

const servidor = await servir();
const navegador = await abrirNavegador();
const erros = [];
const tituloDe = (p) => p.waitForFunction(() => {
  const h = document.querySelector('#main h1');
  return h && h.textContent.trim().length > 0 ? h.textContent.trim() : null;
}, null, { timeout: 15000 }).then((r) => r.jsonValue()).catch(() => '');

try {
  const p = await navegador.newPage({ viewport: { width: 1440, height: 900 } });
  p.on('pageerror', (e) => erros.push(e.message));

  await p.goto(servidor.url + 'documentacao/');
  const h1 = await tituloDe(p);
  checar('documentacao/ renderiza o README', h1.includes('Sócio Digital'), h1);
  // Links para arquivos (PDF) não podem virar rota do Docsify (#/...pdf dá 404)
  const pdf = await p.$eval('#main a[href*="entregaveis-challenge-2-grupo-08-final.pdf"]', (a) => ({ raw: a.getAttribute('href'), abs: a.href })).catch(() => ({ raw: '', abs: '' }));
  const rp = pdf.abs && !pdf.raw.startsWith('#') ? await fetch(pdf.abs) : null;
  checar('PDF do README aponta para o arquivo, não para rota', !!rp && rp.status === 200 && (rp.headers.get('content-type') || '').includes('pdf'), `${pdf.raw} ${rp?.status} ${rp?.headers.get('content-type')}`);
  const pdfSidebar = await p.$$eval('.sidebar-nav a', (as) => as.filter((a) => /\.pdf$/i.test(a.href.split('?')[0])).map((a) => ({ raw: a.getAttribute('href'), abs: a.href })));
  const ruinsSidebar = [];
  for (const l of pdfSidebar) {
    const r = l.raw.startsWith('#') ? null : await fetch(l.abs);
    if (!r || r.status !== 200) ruinsSidebar.push(l.raw);
  }
  checar(`PDFs da sidebar abrem o arquivo (${pdfSidebar.length})`, pdfSidebar.length > 0 && ruinsSidebar.length === 0, ruinsSidebar.join(' '));

  const nLinks = await p.$$eval('.sidebar-nav a', (as) => as.length).catch(() => 0);
  checar('sidebar tem mais de 5 links', nLinks > 5, String(nLinks));
  const linkArq = await p.$('.sidebar-nav a[href*="arquitetura/"]');
  checar('sidebar tem link para arquitetura/', !!linkArq);
  if (linkArq) {
    await linkArq.click();
    await p.waitForFunction(() => location.hash.includes('arquitetura/'));
    await p.waitForTimeout(500);
    const t = await tituloDe(p);
    checar('clicar em arquitetura carrega um h1', t.length > 0 && !t.includes('404'), t);
  }

  await p.goto(servidor.url + 'documentacao/#/arquitetura/arquitetura');
  await tituloDe(p);
  const svg = await p.waitForSelector('.mermaid svg', { timeout: 15000 }).then(() => true).catch(() => false);
  checar('diagrama Mermaid renderiza', svg);

  const antigo = await navegador.newPage();
  antigo.on('pageerror', (e) => erros.push(e.message));
  await antigo.goto(servidor.url + '#/arquitetura/arquitetura');
  await antigo.waitForURL(/documentacao\/#\/arquitetura\/arquitetura/, { timeout: 10000 }).catch(() => {});
  checar('link antigo /#/arquitetura/arquitetura redireciona', antigo.url().includes('documentacao/#/arquitetura/arquitetura'), antigo.url());
  const tA = await tituloDe(antigo);
  checar('link antigo mostra a página certa', tA.length > 0 && !tA.includes('404'), tA);

  await p.goto(servidor.url + 'documentacao/');
  await tituloDe(p);
  await p.fill('.search input', 'reranker');
  const resultados = await p.waitForFunction(() => document.querySelectorAll('.search .matching-post').length, null, { timeout: 15000 })
    .then((r) => r.jsonValue()).catch(() => 0);
  checar('busca por "reranker" encontra resultados', resultados > 0, String(resultados));

  checar('link de volta para a landing', (await p.$('a[href="../"]')) !== null);
  const fonte = await p.$eval('#main h1', (e) => getComputedStyle(e).fontFamily).catch(() => '');
  checar('títulos usam Plus Jakarta Sans', fonte.includes('Plus Jakarta Sans'), fonte);

  checar('nenhum erro de página', erros.length === 0, erros.join(' | '));
} finally {
  await navegador.close();
  await servidor.fechar();
}
process.exit(falhas ? 1 : 0);
