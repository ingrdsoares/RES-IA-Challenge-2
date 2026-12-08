// Verifica a apresentação no navegador. Uso: node scripts/pages/verificar-deck.mjs
import { fileURLToPath } from 'node:url';
import { execFileSync, spawnSync } from 'node:child_process';
import { readFileSync, mkdtempSync } from 'node:fs';
import { tmpdir } from 'node:os';
import { join } from 'node:path';
import { servir } from './servir.mjs';
import { abrirNavegador } from './playwright.mjs';

const ROTEIRO = 17; // slides fora do apêndice
const ATALHOS = { m: 11, a: 7, g: 10 }; // tecla → número do slide

let falhas = 0;
function checar(nome, ok, detalhe = '') {
  console.log(`${ok ? 'OK  ' : 'FALHA'} ${nome}${ok ? '' : ' ' + detalhe}`);
  if (!ok) falhas++;
}

const servidor = await servir();
const navegador = await abrirNavegador();
const erros = [];

async function abrir(caminho, viewport = { width: 1440, height: 900 }) {
  const pagina = await navegador.newPage({ viewport });
  pagina.on('pageerror', (e) => erros.push(`${caminho}: ${e.message}`));
  await pagina.goto(caminho.startsWith('file:') ? caminho : servidor.url + caminho);
  await pagina.waitForFunction(() => document.documentElement.classList.contains('deck-pronto'));
  return pagina;
}
const ativo = (p) => p.evaluate(() => [...document.querySelectorAll('.slide')].findIndex((s) => s.classList.contains('ativo')) + 1);
const hash = (p) => p.evaluate(() => location.hash);
const visiveis = (p) => p.evaluate(() => {
  const slides = [...document.querySelectorAll('.slide')];
  const roteiro = slides.filter((s) => s.dataset.bloco !== 'apendice');
  const ap = slides.filter((s) => s.dataset.bloco === 'apendice');
  return [...roteiro, ...ap].findIndex((s) => s.classList.contains('ativo')) + 1;
});

try {
  // Navegação e endereço
  let p = await abrir('apresentacao/#2');
  checar('#2 abre o 2º slide', (await visiveis(p)) === 2);
  await p.keyboard.press('ArrowRight');
  checar('→ leva a #3', (await hash(p)) === '#3', await hash(p));
  await p.keyboard.press('Home');
  checar('Home volta a #1', (await hash(p)) === '#1', await hash(p));
  await p.keyboard.press('ArrowRight');
  await p.keyboard.press('ArrowRight');
  await p.reload();
  await p.waitForFunction(() => document.documentElement.classList.contains('deck-pronto'));
  checar('recarregar em #3 mantém o 3º', (await visiveis(p)) === 3);
  const rodape = await p.$eval('[data-rodape-numero]', (e) => e.textContent);
  checar(`rodapé mostra "3 / ${ROTEIRO}"`, rodape === `3 / ${ROTEIRO}`, rodape);

  // Atalhos e voltar
  for (const [tecla, numero] of Object.entries(ATALHOS)) {
    await p.keyboard.press('Home');
    await p.keyboard.press(tecla);
    checar(`${tecla.toUpperCase()} leva ao slide ${numero}`, (await visiveis(p)) === numero, String(await visiveis(p)));
    await p.keyboard.press('Backspace');
    checar(`Backspace volta de ${tecla.toUpperCase()} ao 1º`, (await visiveis(p)) === 1);
  }
  await p.keyboard.press('?');
  checar('? abre o painel de atalhos', await p.$eval('[data-atalhos]', (e) => !e.hidden));
  await p.keyboard.press('Escape');

  // Métricas
  checar('slide de métricas tem 9 cartões', (await p.$$eval('[data-metricas] .cartao', (c) => c.length)) === 9);
  checar('faixa provisória presente', (await p.$$('[data-metricas] .faixa-provisoria')).length === 1);
  const pdfVisiveis = await p.$$eval('a[data-pdf]', (as) => as.filter((a) => a.checkVisibility()).length);
  checar('links do PDF ocultos com números provisórios', pdfVisiveis === 0, String(pdfVisiveis));
  await p.close();

  // Conteúdo: rodapé do 1º, imagens e transbordo em 1920×1080
  p = await abrir('apresentacao/#1', { width: 1920, height: 1080 });
  const rod1 = await p.$eval('[data-rodape-numero]', (e) => e.textContent);
  checar(`rodapé do 1º mostra "1 / ${ROTEIRO}"`, rod1 === `1 / ${ROTEIRO}`, rod1);
  const roteiroReal = await p.$$eval('.slide', (s) => s.filter((x) => x.dataset.bloco !== 'apendice').length);
  checar(`roteiro tem ${ROTEIRO} slides`, roteiroReal === ROTEIRO, String(roteiroReal));
  const totalSlides = await p.$$eval('.slide', (s) => s.length);
  const quebradas = [];
  const transbordos = [];
  for (let n = 1; n <= totalSlides; n++) {
    await p.evaluate((h) => { location.hash = h; }, '#' + n);
    await p.waitForTimeout(80);
    const r = await p.evaluate(async () => {
      const s = document.querySelector('.slide.ativo');
      const imgs = [...s.querySelectorAll('img')];
      await Promise.all(imgs.map((i) => (i.complete ? null : new Promise((ok) => { i.onload = i.onerror = ok; }))));
      const ruins = imgs.filter((i) => !i.naturalWidth).map((i) => i.getAttribute('src'));
      const caixa = s.getBoundingClientRect();
      const fora = [...s.querySelectorAll('*')].filter((el) => {
        if (el.closest('[hidden]')) return false;
        const b = el.getBoundingClientRect();
        if (!b.width || !b.height) return false;
        return b.bottom > caixa.bottom + 1 || b.right > caixa.right + 1;
      }).map((el) => el.tagName + '.' + el.className).slice(0, 3);
      return { ruins, fora, id: s.id };
    });
    if (r.ruins.length) quebradas.push(`${n}:${r.ruins.join(',')}`);
    if (r.fora.length) transbordos.push(`${n} (${r.id}): ${r.fora.join(' ')}`);
  }
  checar('todas as imagens carregam', quebradas.length === 0, quebradas.join(' | '));
  await p.evaluate(() => { location.hash = '#17'; });
  await p.waitForTimeout(80);
  checar('slide 17 sem botão de PDF visível', (await p.$$eval('.slide.ativo a[data-pdf]', (as) => as.filter((a) => a.checkVisibility()).length)) === 0);
  checar('nenhum slide transborda em 1920×1080', transbordos.length === 0, transbordos.join(' | '));
  await p.close();

  // Hash inválido ou fora do intervalo
  p = await abrir('apresentacao/#999');
  const total = await p.$$eval('.slide', (s) => s.length);
  checar('#999 abre o último slide', (await visiveis(p)) === total);
  await p.close();
  for (const h of ['#abc', '#0', '#/arquitetura']) {
    p = await abrir('apresentacao/' + h);
    checar(`${h} abre o 1º slide`, (await visiveis(p)) === 1);
    await p.close();
  }

  // Escala em várias janelas
  for (const vp of [{ width: 1440, height: 900 }, { width: 1280, height: 1024 }, { width: 390, height: 844 }, { width: 1920, height: 1080 }]) {
    p = await abrir('apresentacao/#1', vp);
    const r = await p.evaluate(() => {
      const b = document.querySelector('.palco').getBoundingClientRect();
      return { cabe: b.left >= -1 && b.top >= -1 && b.right <= innerWidth + 1 && b.bottom <= innerHeight + 1,
        rolagem: document.scrollingElement.scrollHeight <= innerHeight && document.scrollingElement.scrollWidth <= innerWidth };
    });
    checar(`${vp.width}×${vp.height}: palco cabe sem rolagem`, r.cabe && r.rolagem, JSON.stringify(r));
    await p.close();
  }

  // Abrir direto do disco (file://)
  const arquivo = fileURLToPath(new URL('../../docs/apresentacao/index.html', import.meta.url));
  p = await abrir(`file://${arquivo}#${total}`);
  const linhas = await p.$$eval('[data-metricas-tabela] tbody tr', (l) => l.length);
  checar('file://: tabela do apêndice com 9 linhas', linhas === 9, String(linhas));
  await p.keyboard.press('ArrowLeft');
  checar('file://: ← funciona', (await visiveis(p)) === total - 1);
  await p.close();

  // PDF: gerado por script, bloqueado com números provisórios
  const script = fileURLToPath(new URL('../gerar-pdf-apresentacao.mjs', import.meta.url));
  const destino = join(mkdtempSync(join(tmpdir(), 'pdf-')), 'teste.pdf');
  const bloqueado = spawnSync(process.execPath, [script, destino], { encoding: 'utf8' });
  checar('sem a flag, gerar PDF provisório falha', bloqueado.status === 1 && /Números provisórios/.test(bloqueado.stderr), String(bloqueado.status) + ' ' + bloqueado.stderr.slice(0, 120));
  let paginas = -1;
  try {
    execFileSync(process.execPath, [script, '--permitir-provisorio', destino], { stdio: 'pipe' });
    paginas = (readFileSync(destino, 'latin1').match(/\/Type\s*\/Page[^s]/g) || []).length;
  } catch (e) {
    paginas = -2;
  }
  checar(`PDF tem uma página por slide (${total})`, paginas === total, String(paginas));

  // Afirmações dos slides sustentadas pelo código da main (transparência com a banca)
  p = await abrir('apresentacao/#1');
  const textoDe = (id) => p.$eval('#' + id, (e) => e.textContent.replace(/\s+/g, ' '));
  checar('slide LGPD não promete exclusão de conta inexistente', !(await textoDe('lgpd')).includes('Direito de exclusão'));
  checar('slide RAG marca o que ainda está em PR', /PRs? #67 e #70/.test(await textoDe('rag')));
  const exageros = ['Cada afirmação aponta', 'só pode afirmar o que cita'];
  const todo = await p.$eval('.palco', (e) => e.textContent.replace(/\s+/g, ' '));
  checar('sem frases que exageram a garantia de citação', exageros.every((x) => !todo.includes(x)), exageros.filter((x) => todo.includes(x)).join(' | '));
  await p.close();

  checar('nenhum erro de página', erros.length === 0, erros.join(' | '));
} finally {
  await navegador.close();
  await servidor.fechar();
}
process.exit(falhas ? 1 : 0);
