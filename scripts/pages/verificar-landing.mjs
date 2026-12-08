// Verifica a landing no navegador. Uso: node scripts/pages/verificar-landing.mjs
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
try {
  const p = await navegador.newPage({ viewport: { width: 1440, height: 900 } });
  p.on('pageerror', (e) => erros.push(e.message));
  await p.goto(servidor.url);
  await p.evaluate(() => document.fonts.ready);

  const h1 = await p.$eval('h1', (e) => e.textContent.replace(/\s+/g, ' ').trim()).catch(() => '');
  checar('h1 é "Sua rotina fiscal, em ordem."', h1.includes('Sua rotina fiscal, em ordem.'), h1);
  const fonte = await p.$eval('h1', (e) => getComputedStyle(e).fontFamily).catch(() => '');
  checar('h1 usa Plus Jakarta Sans', fonte.includes('Plus Jakarta Sans'), fonte);

  const links = await p.$$eval('a', (as) => as.map((a) => ({ texto: a.textContent.trim(), href: a.getAttribute('href') })));
  const achar = (texto) => links.find((l) => l.texto.includes(texto));
  checar('"Ver apresentação" aponta para apresentacao/', achar('Ver apresentação')?.href === 'apresentacao/', JSON.stringify(achar('Ver apresentação')));
  checar('"Documentação" aponta para documentacao/', achar('Documentação')?.href === 'documentacao/', JSON.stringify(achar('Documentação')));
  checar('"GitHub" aponta para o repositório', achar('GitHub')?.href === 'https://github.com/ingrdsoares/RES-IA-Challenge-2', JSON.stringify(achar('GitHub')));
  for (const caminho of ['apresentacao/', 'documentacao/']) {
    const r = await fetch(servidor.url + caminho);
    checar(`${caminho} responde 200`, r.status === 200, String(r.status));
  }

  checar('#resultados tem 9 cartões', (await p.$$eval('#resultados .cartao.metrica', (c) => c.length)) === 9);
  checar('#resultados mostra a faixa provisória', (await p.$$('#resultados .faixa-provisoria')).length === 1);
  const img = await p.$eval('.hero img', (i) => i.naturalWidth).catch(() => 0);
  checar('captura do hero carrega', img > 0, String(img));
  const prop = await p.$eval('.hero img', (i) => { const b = i.getBoundingClientRect(); return b.width / b.height; });
  checar('captura do hero mantém a proporção 16:10', Math.abs(prop - 1.6) < 0.02, String(prop));
  for (const id of ['o-que-faz', 'como-funciona', 'resultados', 'equipe']) {
    checar(`seção #${id} existe`, (await p.$(`#${id}`)) !== null);
  }

  const corpo = await p.$eval('main', (e) => e.textContent.replace(/\s+/g, ' '));
  checar('landing sem exagero sobre citações', !corpo.includes('Cada afirmação aponta'));
  checar('landing não descreve busca planejada como pronta', !corpo.includes('Busca planejada'));

  const m = await navegador.newPage({ viewport: { width: 390, height: 844 } });
  m.on('pageerror', (e) => erros.push(e.message));
  await m.goto(servidor.url);
  const larg = await m.evaluate(() => ({ sw: document.documentElement.scrollWidth, iw: innerWidth }));
  checar('390 px: sem rolagem horizontal', larg.sw <= larg.iw, JSON.stringify(larg));

  checar('nenhum erro de página', erros.length === 0, erros.join(' | '));
} finally {
  await navegador.close();
  await servidor.fechar();
}
process.exit(falhas ? 1 : 0);
