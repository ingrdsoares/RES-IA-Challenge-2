# GitHub Pages: landing, apresentação e documentação — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Trocar o Pages (hoje só Docsify) por uma landing na raiz, uma apresentação navegável pelo teclado em `/apresentacao/` e a documentação Docsify em `/documentacao/`, tudo no visual do app Sócio Digital.

**Architecture:** Páginas estáticas dentro de `docs/`, que o workflow existente publica como raiz do site. CSS e dados são compartilhados em `docs/assets/`. A lógica pura (status das métricas, navegação do deck) fica em módulos JS que funcionam no navegador por `<script>` e são testados no Node com `node --test`. O comportamento das páginas é verificado por scripts Playwright, que usam o pacote de `frontend/node_modules` e o Chrome instalado (`channel: 'chrome'`).

**Tech Stack:** HTML, CSS e JS puros (ES2020, sem build); Node 24 (`node:test`, `node:http`); Playwright (já em `frontend/`); Docsify 4 por CDN (só na documentação).

**Spec:** `docs/superpowers/specs/2026-12-08-github-pages-apresentacao-design.md`

## Global Constraints

- Tudo vive em `docs/`, e `.github/workflows/pages.yml` não muda.
- Só caminhos relativos: o site é servido em `/RES-IA-Challenge-2/`.
- Sem build: nada de React, Vite ou npm no Pages. A apresentação e a landing não usam CDN; a documentação continua com o Docsify por CDN.
- A paleta é copiada de `frontend/src/tokens.css`, com os mesmos nomes de variável: `--palette-apricot #ffb346`, `--palette-cream #fcf8ed`, `--palette-honey #ffd166`, `--palette-orange #ff9f1c`, `--palette-blue #118ab2`, `--palette-navy #073b4c`.
- Fonte: Plus Jakarta Sans, servida de `docs/assets/fonts/`. Títulos em peso 650 com `letter-spacing: -0.065em`.
- O texto sobre damasco e mel é azul-petróleo, com contraste AA.
- Nenhum `.md` de `docs/` muda de lugar.
- O selo de meta é sempre calculado de `valor` × `meta` × `sentido`; métrica com `valor: null` mostra "N/D · sem medição".
- Enquanto `provisorio: true`, aparece a faixa "Valores provisórios: a atualizar" e o link "Baixar PDF" fica oculto.
- Animações respeitam `prefers-reduced-motion`.
- Não criar pasta chamada `lib/`, `dist/` ou `build/`: o `.gitignore` da raiz as ignora.
- Toda a interface é em pt-BR, com números no formato brasileiro (vírgula decimal).

## Review Focus

1. **Hash inválido ou fora do intervalo** (`#0`, `#999`, `#abc`, `#/arquitetura` dentro do deck): abre o slide 1, ou o último quando o número passa do total, sem erro no console. Teste na Task 3.
2. **Janela com proporção diferente de 16:9** (1280×1024, 390×844 em retrato): o slide escala inteiro, sem barra de rolagem nem corte. Teste na Task 3; captura de 390×844 na Task 4.
3. **Abrir por `file://`** (alguém dá dois cliques no `index.html` da apresentação): os cartões de métrica aparecem e a navegação funciona. Teste na Task 3.
4. **Link antigo da documentação** (`/RES-IA-Challenge-2/#/arquitetura/arquitetura`): cai na página certa da documentação, não na landing. Teste na Task 7.
5. **Imagens e links relativos dentro dos `.md`** depois do `basePath: '../'`: a imagem `media/assistente-fiscal.png` do `README.md` carrega (status 200). Teste na Task 7.

---

## Estrutura de arquivos

```
docs/
  index.html                       Task 6  landing (substitui o shell do Docsify)
  assets/tokens.css                Task 1  tokens do app
  assets/site.css                  Task 1  base, botões, cartões, selos, pasta fiscal, faixa provisória
  assets/fonts/*.woff2, OFL.txt    Task 1
  assets/img/logo.svg              Task 1  Layers3 sobre quadrado damasco
  assets/img/qr-pages.svg, qr-github.svg   Task 4
  assets/metricas.js               Task 2  window.METRICAS
  assets/metricas-cards.js         Task 2  lógica e renderização dos cartões
  apresentacao/index.html          Task 3 (esqueleto), Task 4 (conteúdo)
  apresentacao/deck.css            Task 3, impressão na Task 5
  apresentacao/deck.js             Task 3
  apresentacao/socio-digital-apresentacao.pdf   gerado pelo grupo depois (não commitar provisório)
  documentacao/index.html          Task 7
  documentacao/tema.css            Task 7
scripts/pages/
  servir.mjs                       Task 1  serve docs/ em /RES-IA-Challenge-2/
  playwright.mjs                   Task 1  carrega @playwright/test de frontend/node_modules
  verificar-deck.mjs               Task 3
  verificar-landing.mjs            Task 6
  verificar-documentacao.mjs       Task 7
  capturas.mjs                     Task 4  gera PNGs no scratchpad
scripts/gerar-pdf-apresentacao.mjs Task 5
tests/pages/
  metricas.test.mjs                Task 2
  deck.test.mjs                    Task 3
```

---

### Task 1: Base compartilhada e servidor local

**Files:**
- Create: `docs/assets/tokens.css`, `docs/assets/site.css`, `docs/assets/fonts/plus-jakarta-sans-latin-wght-normal.woff2`, `docs/assets/fonts/plus-jakarta-sans-latin-ext-wght-normal.woff2`, `docs/assets/fonts/OFL.txt`, `docs/assets/img/logo.svg`
- Create: `scripts/pages/servir.mjs`, `scripts/pages/playwright.mjs`
- Create (temporário, apagado no fim da task): `docs/assets/_amostra.html`

**Interfaces:**
- Produces:
  - `servir({ porta = 0 } = {}) → Promise<{ url: string, fechar(): Promise<void> }>`, em `scripts/pages/servir.mjs`. A `url` termina em `/RES-IA-Challenge-2/`; caminhos fora do prefixo dão 404. Rodar direto (`node scripts/pages/servir.mjs 4173`) deixa o servidor no ar e imprime a URL.
  - `abrirNavegador() → Promise<import('@playwright/test').Browser>`, em `scripts/pages/playwright.mjs`. Usa `createRequire(new URL('../../frontend/package.json', import.meta.url))` para resolver `@playwright/test` e chama `chromium.launch({ channel: 'chrome' })`.
  - Classes CSS em `site.css`, usadas pelas Tasks 2 a 7:
    - `.btn`, `.btn--primario`, `.btn--secundario`;
    - `.cartao`, `.selo`, `.selo--ok` (azul), `.selo--abaixo` (mel), `.selo--nd` (cinza);
    - `.pasta` (aba mel com papel branco, como `.lp-folder`/`.lp-paper` em `frontend/src/pages/landing.css`);
    - `.faixa-provisoria`, `.marca` (logo com o nome "Sócio Digital").

- [ ] **Step 1: Baixar a fonte.** No scratchpad, rode `npm pack @fontsource-variable/plus-jakarta-sans` e extraia. Copie `files/plus-jakarta-sans-latin-wght-normal.woff2`, `files/plus-jakarta-sans-latin-ext-wght-normal.woff2` e o `LICENSE` (como `OFL.txt`) para `docs/assets/fonts/`.
- [ ] **Step 2: Criar `tokens.css`.** Copie o bloco `:root` do tema original de `frontend/src/tokens.css` (sem o bloco `azul-areia`). Acrescente os dois `@font-face` (`font-family: 'Plus Jakarta Sans'`, `font-weight: 200 800`, `font-display: swap`, com `unicode-range` latin e latin-ext como no fontsource).
- [ ] **Step 3: Criar `logo.svg`.** Um quadrado de 40×40, raio 10, preenchido `#ffb346`, com os paths do ícone Lucide `Layers3` (copiados de `frontend/node_modules/lucide-react/dist/esm/icons/layers-3.js`) em traço `#073b4c`, `stroke-width` 2.2, centralizado.
- [ ] **Step 4: Criar `site.css`** com as classes listadas em Interfaces. Valores de referência: raio de controle 8 px, de painel 14 px; botão de 48 px de altura mínima, peso 650 (como `.lp-btn`); fundo da página `var(--surface-page)`.
- [ ] **Step 5: Implementar `servir.mjs` e `playwright.mjs`.** O servidor usa `node:http`, mapeia as extensões html, css, js, svg, png, woff2, pdf, md e json para os tipos MIME, e serve `index.html` para diretórios. Pedidos a um diretório sem barra final (`/RES-IA-Challenge-2/apresentacao`) são redirecionados com 301 para a versão com barra, como faz o GitHub Pages.
- [ ] **Step 6: Verificar a base.** Crie `docs/assets/_amostra.html`, que usa um botão primário, um cartão com cada selo, a pasta, a faixa provisória e a marca. Rode um script rápido com `abrirNavegador()` e `servir()` que abre a amostra. Ele confere que `document.fonts.check('650 16px "Plus Jakarta Sans"')` é `true` e que `getComputedStyle(btn).backgroundColor` é `rgb(255, 179, 70)`, e salva uma captura em PNG no scratchpad. Olhe a captura.
  Expected: as duas checagens passam e a captura mostra a fonte e as cores do app.
- [ ] **Step 7: Apagar `_amostra.html` e fazer o commit.**
```bash
git add docs/assets scripts/pages
git commit -m "feat(pages): base visual do app e servidor local de verificação"
```

---

### Task 2: Dados e cartões de métrica

**Files:**
- Create: `docs/assets/metricas.js`, `docs/assets/metricas-cards.js`
- Test: `tests/pages/metricas.test.mjs`

**Interfaces:**
- Produces, em `metricas-cards.js` (expõe `window.MetricasCards` no navegador e `module.exports` no Node):
  - `statusMetrica(m) → 'ok' | 'abaixo' | 'nd'`.
  - `formatarValor(m) → string`. Formatos:
    - `percentual`: `0.962 → "96,2%"`;
    - `decimal`: `0.771 → "0,771"`;
    - `segundos`: `6.6 → "6,6 s"`;
    - `null → "N/D"`.
  - `formatarMeta(m) → string`, por exemplo `"meta ≥ 95%"` ou `"meta ≤ 7 s"`.
  - `posicaoBarra(m) → { valor: number, meta: number }`: frações de 0 a 1 de `valor/escala` e `meta/escala`, cortadas no intervalo; `escala` vale 1 quando ausente.
  - `renderCartoes(container: Element, dados = window.METRICAS, { ids?: string[] } = {}) → void`: monta um `.cartao` por métrica, na ordem do arquivo ou de `ids`, e insere `.faixa-provisoria` antes da grade quando `dados.provisorio`.
  - `renderTabela(container: Element, dados = window.METRICAS) → void`: tabela completa (nome, valor, meta, status, conjunto e data) para o apêndice.
- Formato do dado: objeto `{ atualizado_em, provisorio, conjunto, metricas: [{ id, nome, valor, meta, sentido: 'maior'|'menor', formato, escala? }] }`.

- [ ] **Step 1: Escrever o teste que falha.** Use `createRequire` para carregar `../../docs/assets/metricas-cards.js`.
```js
test('status calculado pelo sentido', () => {
  assert.equal(statusMetrica({ valor: 0.962, meta: 0.95, sentido: 'maior' }), 'ok');
  assert.equal(statusMetrica({ valor: 0.95, meta: 0.95, sentido: 'maior' }), 'ok');   // igual atinge
  assert.equal(statusMetrica({ valor: 0.9, meta: 1, sentido: 'maior' }), 'abaixo');
  assert.equal(statusMetrica({ valor: 6.6, meta: 7, sentido: 'menor' }), 'ok');
  assert.equal(statusMetrica({ valor: 12.9, meta: 7, sentido: 'menor' }), 'abaixo');
  assert.equal(statusMetrica({ valor: null, meta: 0.8, sentido: 'maior' }), 'nd');
});
test('formato brasileiro', () => {
  assert.equal(formatarValor({ valor: 0.962, formato: 'percentual' }), '96,2%');
  assert.equal(formatarValor({ valor: 0.771, formato: 'decimal' }), '0,771');
  assert.equal(formatarValor({ valor: 6.6, formato: 'segundos' }), '6,6 s');
  assert.equal(formatarValor({ valor: null, formato: 'decimal' }), 'N/D');
  assert.equal(formatarMeta({ meta: 0.95, sentido: 'maior', formato: 'percentual' }), 'meta ≥ 95%');
  assert.equal(formatarMeta({ meta: 7, sentido: 'menor', formato: 'segundos' }), 'meta ≤ 7 s');
});
test('barra cortada em 0..1', () => {
  assert.deepEqual(posicaoBarra({ valor: 6.6, meta: 7, escala: 10 }), { valor: 0.66, meta: 0.7 });
  assert.deepEqual(posicaoBarra({ valor: 30, meta: 15, escala: 20 }), { valor: 1, meta: 0.75 });
  assert.deepEqual(posicaoBarra({ valor: 0.5, meta: 0.8 }), { valor: 0.5, meta: 0.8 });
});
test('dados reais completos e coerentes', () => {
  // carrega docs/assets/metricas.js num contexto vm com { window: {} }
  assert.equal(dados.provisorio, true);
  assert.deepEqual(dados.metricas.map(m => m.id), ['citacao', 'recall8', 'mrr8', 'artigo',
    'recusa_fora', 'recusa_indevida', 'esclarecimento', 'latencia_mediana', 'latencia_p95']);
  for (const m of dados.metricas) assert.ok(['maior', 'menor'].includes(m.sentido) && m.nome && m.formato);
});
```
- [ ] **Step 2: Rodar o teste e conferir que falha.** Run: `node --test tests/pages/` Expected: FAIL (o módulo não existe).
- [ ] **Step 3: Criar `metricas.js`** com `window.METRICAS`, `provisorio: true`, `atualizado_em: "2026-12-07"` e `conjunto: "teste_ampliado (81 perguntas × 3)"`. Valores da spec:

| id | nome | valor | meta | sentido | formato | escala |
|---|---|---|---|---|---|---|
| citacao | Citação suportada | 0.962 | 0.95 | maior | percentual | |
| recall8 | Recall@8 (leniente) | 0.771 | 0.80 | maior | decimal | |
| mrr8 | MRR@8 (leniente) | 0.667 | 0.65 | maior | decimal | |
| artigo | Artigo esperado | 0.897 | 0.80 | maior | percentual | |
| recusa_fora | Recusa fora do acervo | 0.9 | 1 | maior | percentual | |
| recusa_indevida | Recusa indevida | 0.033 | 0.05 | menor | percentual | 0.2 |
| esclarecimento | Esclarecimento correto | 0.933 | 0.80 | maior | percentual | |
| latencia_mediana | Latência mediana | 6.6 | 7 | menor | segundos | 10 |
| latencia_p95 | Latência p95 | 12.9 | 15 | menor | segundos | 20 |

  Um comentário no topo explica como atualizar os números, que o selo é calculado e que, com os números finais, é preciso pôr `provisorio: false` e gerar o PDF (Task 5).
- [ ] **Step 4: Implementar `metricas-cards.js`.**
  - Envolva o código numa IIFE que exporta para `window` ou para `module`.
  - Use `Intl.NumberFormat('pt-BR')`, com o número de casas do valor original (no máximo 3) e sem zeros à direita.
  - Selo: "Meta atingida", "Abaixo da meta" ou "N/D · sem medição".
  - Barra: um trilho com o preenchimento até `valor` e um traço vertical na `meta`; métrica `nd` fica sem barra.
- [ ] **Step 5: Rodar o teste e conferir que passa.** Run: `node --test tests/pages/` Expected: PASS (4 testes).
- [ ] **Step 6: Fazer o commit.**
```bash
git add docs/assets/metricas.js docs/assets/metricas-cards.js tests/pages/metricas.test.mjs
git commit -m "feat(pages): métricas da banca num arquivo só, com selo calculado"
```

---

### Task 3: Motor da apresentação

**Files:**
- Create: `docs/apresentacao/index.html` (esqueleto com 4 slides de teste), `docs/apresentacao/deck.css`, `docs/apresentacao/deck.js`
- Test: `tests/pages/deck.test.mjs`, `scripts/pages/verificar-deck.mjs`

**Interfaces:**
- Consumes: `site.css`, `tokens.css`, `MetricasCards.renderCartoes`, `MetricasCards.renderTabela` (Task 2); `servir`, `abrirNavegador` (Task 1).
- Produces:
  - **Marcação de slide:** `<section class="slide" data-bloco="abertura|solucao|como-funciona|resultados|engenharia|fechamento|apendice" data-atalho="m|a|g" id="...">`.
    - Slides com `data-bloco="apendice"` entram depois dos demais e não contam no total exibido do roteiro.
    - Um elemento `[data-metricas]` recebe `renderCartoes`; `[data-metricas-tabela]` recebe `renderTabela`.
  - **Funções puras de `deck.js`** (exportadas como as de `metricas-cards.js`):
    - `indiceDoHash(hash: string, total: number) → number`: índice base 0. `'#3' → 2`; vazio, `#0`, `#abc` ou `#/x` dá 0; acima do total dá `total - 1`.
    - `hashDoIndice(i: number) → string`: `0 → '#1'`.
    - `proximo(i, total) → number` e `anterior(i) → number`: param nas bordas.
    - `escalaPara(larguraJanela, alturaJanela, base = { w: 1600, h: 900 }) → number`: `min(lw/w, lh/h)`.
  - **Teclas:**
    - `→`, `PageDown`, espaço: avança. `←`, `PageUp`: volta. `Home` e `End`: primeiro e último.
    - `F`: tela cheia. `?`: liga e desliga o painel de atalhos. `M`, `A` e `G`: saltam para o slide com o `data-atalho` correspondente e empilham o índice de origem. `Backspace` ou o botão `.voltar`: desempilha.
    - Teclas com Ctrl, Cmd ou Alt são ignoradas.
  - **Rodapé:** nome do bloco, `n / total` e dica "← → navegar · ? atalhos".

- [ ] **Step 1: Escrever o teste unitário que falha.**
```js
test('hash → índice', () => {
  assert.equal(indiceDoHash('#3', 17), 2);
  for (const h of ['', '#', '#0', '#abc', '#/arquitetura', '#-2']) assert.equal(indiceDoHash(h, 17), 0);
  assert.equal(indiceDoHash('#999', 17), 16);
  assert.equal(hashDoIndice(0), '#1');
});
test('navegação para nas bordas', () => {
  assert.equal(proximo(16, 17), 16); assert.equal(anterior(0), 0); assert.equal(proximo(3, 17), 4);
});
test('escala mantém 16:9 inteiro', () => {
  assert.equal(escalaPara(1600, 900), 1);
  assert.equal(escalaPara(1280, 1024), 0.8);
  assert.equal(escalaPara(390, 844), 390 / 1600);
});
```
- [ ] **Step 2: Rodar e conferir que falha.** Run: `node --test tests/pages/` Expected: FAIL (`deck.js` não existe).
- [ ] **Step 3: Implementar `deck.js`, `deck.css` e o esqueleto de `index.html`.**
  - O palco tem 1600×900 e é centralizado com `transform: scale(var(--escala))`. A escala é recalculada no `resize`, e `html, body` ficam com `overflow: hidden`.
  - Só o slide ativo fica visível. A entrada faz fade e sobe 12 px, e a animação é desligada com `prefers-reduced-motion`.
  - O esqueleto tem 4 slides: capa, um de `data-atalho="a"`, um de `data-atalho="m"` com `[data-metricas]` e um de apêndice com `[data-metricas-tabela]` e botão `.voltar`.
  - Scripts carregados por `<script src>` relativo, sem `type=module`, para funcionar por `file://`.
- [ ] **Step 4: Rodar o teste unitário.** Run: `node --test tests/pages/` Expected: PASS.
- [ ] **Step 5: Escrever `verificar-deck.mjs`** (sai com código 1 na primeira falha e imprime OK por checagem). Checagens:
  - Abrir `apresentacao/#2` mostra o 2º slide ativo; `→` muda `location.hash` para `#3`; `Home` volta a `#1`; recarregar em `#3` mantém o 3º.
  - Com `#999` abre o último slide do roteiro; com `#abc` abre o 1º. Nenhum `pageerror` em todo o script.
  - `M` vai para o slide de métricas, e `Backspace` retorna ao slide de antes.
  - Com viewports de 1440×900, 1280×1024 e 390×844, o retângulo do slide ativo cabe na janela e `document.scrollingElement.scrollHeight <= innerHeight`.
  - O slide de métricas tem 9 `.cartao` e uma `.faixa-provisoria`.
  - Abrindo `file://<caminho absoluto>/docs/apresentacao/index.html#4`, a tabela do apêndice tem 9 linhas no corpo e `→` não lança erro.
- [ ] **Step 6: Rodar a verificação.** Run: `node scripts/pages/verificar-deck.mjs` Expected: todas as linhas OK, saída 0.
- [ ] **Step 7: Fazer o commit.**
```bash
git add docs/apresentacao tests/pages/deck.test.mjs scripts/pages/verificar-deck.mjs
git commit -m "feat(pages): motor da apresentação com teclado, hash por slide e escala 16:9"
```

---

### Task 4: Conteúdo da apresentação

**Files:**
- Modify: `docs/apresentacao/index.html` (substitui os slides de teste pelo roteiro), `docs/apresentacao/deck.css` (layouts)
- Create: `docs/assets/img/qr-pages.svg`, `docs/assets/img/qr-github.svg`, `scripts/pages/capturas.mjs`
- Modify: `scripts/pages/verificar-deck.mjs` (ajusta os índices e acrescenta as checagens abaixo)

**Interfaces:**
- Consumes: a marcação e os atalhos da Task 3, `renderCartoes`/`renderTabela` da Task 2 e as classes da Task 1.
- Produces: `capturas.mjs [saida]` grava `slide-NN.png` em 1920×1080 para cada slide, mais `slide-11-390.png` em 390×844. O padrão de saída é o scratchpad.

- [ ] **Step 1: Criar os layouts reutilizáveis em `deck.css`.** Classes:
  - `.l-capa` e `.l-titulo-texto`;
  - `.l-duas-colunas`, `.l-grade-cartoes` (de 3 a 5 colunas);
  - `.l-imagem` (captura numa moldura de navegador com três bolinhas e barra de endereço);
  - `.l-diagrama`, `.l-faixa-escura` (fundo azul-petróleo com texto creme).
  - Etiqueta de bloco com uma cor por bloco, todas tiradas da paleta.
- [ ] **Step 2: Escrever os 17 slides e o apêndice, na ordem da tabela da spec.**
  - Cada `<section>` começa com um comentário `<!-- fonte: caminho/do/arquivo.md -->`. Fontes:
    - personas e problema: `docs/projeto/definicao-projeto.md` §2 e §5;
    - recursos: tabela do `README.md`;
    - arquitetura: `docs/arquitetura/arquitetura.md`;
    - dados: `docs/dados/fontes-normas.md` e os 155.781 trechos da `knowledge_base_v2`;
    - RAG: híbrida, reranker `bge-reranker-v2-m3`, Qwen3-Embedding-0.6B e busca planejada (PR #70);
    - guardrails: PR #66 e `backend/api/app/guardrails.py`;
    - MLOps: `docs/arquitetura/devops-mlops.md` e `.github/workflows/ci.yml`;
    - LGPD: `docs/arquitetura/lgpd-e-privacidade.md` e o aviso de envio à DeepSeek das diretrizes;
    - equipe: `docs/projeto/equipe.md`.
  - Slide 6 (demo): `docs/media/assistente-fiscal.png` e `docs/media/pr-37/resposta-citacao.png` em `.l-imagem`. Referencie por `../media/...`, sem copiar.
  - Slide 7: o diagrama é desenhado em HTML/CSS ou SVG embutido nas cores do app, com o fluxo frontend → API FastAPI → (Qdrant híbrido → reranker) → LLM DeepSeek → resposta com citações, e Postgres e Langfuse ao lado. Leva `data-atalho="a"`.
  - Slide 10 leva `data-atalho="g"`, e o slide 11 leva `data-atalho="m"` com `<div data-metricas>`.
  - Slide 12 (como medimos): 81 perguntas × 3 repetições, os conjuntos de desenvolvimento e final, e o que é leniente e estrito.
  - O apêndice tem só a tabela de métricas e o botão `.voltar`.
  - Nenhum texto de slide passa de ~40 palavras fora de listas.
- [ ] **Step 3: Gerar os QR codes.** No scratchpad: `npx qrcode -t svg -c "#073b4c" ... -o qr-pages.svg https://ingrdsoares.github.io/RES-IA-Challenge-2/` e `qr-github.svg` para `https://github.com/ingrdsoares/RES-IA-Challenge-2`. Copie os dois para `docs/assets/img/`. Use o fundo transparente se a ferramenta permitir; senão, creme.
- [ ] **Step 4: Ampliar `verificar-deck.mjs`.** Novas checagens:
  - O roteiro tem 17 slides, e o rodapé do 1º mostra `1 / 17`.
  - `M`, `A` e `G` levam aos slides 11, 7 e 10.
  - Todas as `<img>` dos slides têm `naturalWidth > 0`.
  - Em 1920×1080, nenhum slide tem filho com `scrollHeight > clientHeight` dentro de `.slide`, ou seja, nada transborda.
- [ ] **Step 5: Rodar as verificações e olhar as capturas.** Run: `node scripts/pages/verificar-deck.mjs && node scripts/pages/capturas.mjs` Expected: tudo OK. Abra cada PNG e confira hierarquia, alinhamento, contraste e se cada slide lembra o app; corrija e repita.
- [ ] **Step 6: Fazer o commit.**
```bash
git add docs/apresentacao docs/assets/img scripts/pages
git commit -m "feat(pages): roteiro da apresentação para a banca no visual do app"
```

---

### Task 5: PDF da apresentação

**Files:**
- Modify: `docs/apresentacao/deck.css` (`@media print`), `docs/apresentacao/deck.js` (link do PDF)
- Create: `scripts/gerar-pdf-apresentacao.mjs`
- Modify: `scripts/pages/verificar-deck.mjs`

**Interfaces:**
- Consumes: `servir`, `abrirNavegador`; `window.METRICAS.provisorio`.
- Produces: `node scripts/gerar-pdf-apresentacao.mjs [--permitir-provisorio] [saida]`, que grava `docs/apresentacao/socio-digital-apresentacao.pdf` por `page.pdf({ width: '1600px', height: '900px', printBackground: true })`. Sem a flag, recusa com código 1 e a mensagem "Números provisórios: atualize docs/assets/metricas.js antes de gerar o PDF" quando `provisorio` é `true`.

- [ ] **Step 1: Acrescentar ao `verificar-deck.mjs`:**
  - Com `provisorio: true`, `a[data-pdf]` não está visível.
  - `gerar-pdf-apresentacao.mjs --permitir-provisorio <scratchpad>/teste.pdf` produz um PDF cuja contagem de `/Type /Page` é igual ao número total de slides, apêndice incluído.
  - Sem a flag, o script sai com código 1.
- [ ] **Step 2: Rodar e conferir que falha.** Run: `node scripts/pages/verificar-deck.mjs` Expected: FAIL nas checagens novas.
- [ ] **Step 3: Implementar.**
  - No `@media print`, todos os slides aparecem, um por página, com `@page { size: 1600px 900px; margin: 0 }`, sem escala, sem rodapé de navegação e sem animação.
  - O link "Baixar PDF" fica no slide 17 e no painel `?`, com `data-pdf`, e só aparece se `!METRICAS.provisorio`.
- [ ] **Step 4: Rodar e conferir que passa.** Run: `node scripts/pages/verificar-deck.mjs` Expected: tudo OK. Abra o PDF de teste e confira 2 ou 3 páginas.
- [ ] **Step 5: Fazer o commit** (sem PDF provisório no repositório).
```bash
git add docs/apresentacao scripts/gerar-pdf-apresentacao.mjs scripts/pages/verificar-deck.mjs
git commit -m "feat(pages): PDF da apresentação gerado por script, bloqueado com números provisórios"
```

---

### Task 6: Landing

**Files:**
- Modify: `docs/index.html` (troca o shell do Docsify pela landing; o shell é recriado na Task 7, então copie o conteúdo atual para `docs/documentacao/index.html` **nesta** task, sem alterar nada, para o site nunca ficar sem documentação)
- Create: `docs/assets/landing.css`
- Test: `scripts/pages/verificar-landing.mjs`

**Interfaces:**
- Consumes: as classes de `site.css`, `renderCartoes` e `logo.svg`.
- Produces: a função de redirecionamento inline no `<head>`, primeira coisa executada: `if (location.hash.startsWith('#/')) location.replace('documentacao/' + location.search + location.hash)`.

- [ ] **Step 1: Escrever `verificar-landing.mjs`.** Checagens:
  - O `h1` contém "Sua rotina fiscal, em ordem.".
  - Os links "Ver apresentação", "Documentação" e "GitHub" apontam para `apresentacao/`, `documentacao/` e `https://github.com/ingrdsoares/RES-IA-Challenge-2`, e os dois relativos respondem 200.
  - `#resultados` tem 9 `.cartao`.
  - Em 390 px de largura não há rolagem horizontal (`scrollWidth <= innerWidth`).
  - Nenhum `pageerror`, e o `h1` usa Plus Jakarta Sans.
- [ ] **Step 2: Rodar e conferir que falha.** Run: `node scripts/pages/verificar-landing.mjs` Expected: FAIL.
- [ ] **Step 3: Implementar a landing com as seções da spec.**
  - Cabeçalho; hero com o selo "Residência em IA · Grupo 08", o subtítulo do `README.md` e a captura `media/assistente-fiscal.png` dentro de `.pasta`.
  - Seções "01 O que faz" (5 cartões com ícone Lucide em SVG embutido), "02 Como funciona" (faixa azul-petróleo, 4 passos), "03 Resultados" (`renderCartoes`) e "04 Equipe" (de `docs/projeto/equipe.md`).
  - Rodapé com o aviso "Protótipo acadêmico. As respostas são informativas e não substituem um profissional contábil."
  - Layout base como em `frontend/src/pages/landing.css`: largura `min(1200px, 100% - 96px)`, hero em 2 colunas que viram 1 abaixo de 900 px.
- [ ] **Step 4: Rodar e conferir que passa.** Run: `node scripts/pages/verificar-landing.mjs` Expected: tudo OK. Tire capturas em 1440 e 390 de largura e olhe-as.
- [ ] **Step 5: Fazer o commit.**
```bash
git add docs/index.html docs/assets/landing.css docs/documentacao/index.html scripts/pages/verificar-landing.mjs
git commit -m "feat(pages): landing do Sócio Digital na raiz do Pages"
```

---

### Task 7: Documentação em `/documentacao/`

**Files:**
- Modify: `docs/documentacao/index.html` (cópia da Task 6)
- Create: `docs/documentacao/tema.css`
- Test: `scripts/pages/verificar-documentacao.mjs`

**Interfaces:**
- Consumes: `tokens.css` e fontes (Task 1); o redirecionamento da landing (Task 6).

- [ ] **Step 1: Escrever `verificar-documentacao.mjs`.** Checagens:
  - `documentacao/` renderiza o `README.md`: `#main h1` contém "Sócio Digital", e `img[src*="assistente-fiscal.png"]` tem `naturalWidth > 0`.
  - A sidebar tem mais de 5 links, e clicar no primeiro link para `arquitetura/` carrega um `h1` não vazio.
  - Abrir `/RES-IA-Challenge-2/#/arquitetura/arquitetura` termina com URL contendo `documentacao/#/arquitetura/arquitetura` e `h1` não vazio.
  - Uma página com bloco Mermaid (ache uma com `grep -l '```mermaid' docs -r`) renderiza um `svg` dentro de `.mermaid`.
  - A busca por "reranker" retorna pelo menos um resultado.
  - Há um link visível de volta para a landing (`a[href="../"]`).
- [ ] **Step 2: Rodar e conferir que falha.** Run: `node scripts/pages/verificar-documentacao.mjs` Expected: FAIL (sem `basePath`, os `.md` não carregam).
- [ ] **Step 3: Ajustar o `$docsify`.**
  - `basePath: '../'`, `homepage: 'README.md'`, `loadSidebar: '_sidebar.md'`, `relativePath: false`.
  - `name` com o logo e link para `../`, e `nameLink: '../'`.
  - `search.paths: 'auto'` (se a busca não indexar com `basePath`, liste os caminhos de `_sidebar.md`).
- [ ] **Step 4: Criar `tema.css`**, carregado depois do `vue.css`:
  - `--theme-color: var(--palette-blue)`;
  - sidebar com fundo `var(--palette-navy)`, texto creme e item ativo com fundo mel e texto azul-petróleo;
  - corpo com `var(--font-ui)`, títulos em peso 650 com o tracking apertado;
  - tabelas e blocos de código com bordas `var(--border-subtle)`.
  - Importa `../assets/tokens.css`.
- [ ] **Step 5: Rodar e conferir que passa.** Run: `node scripts/pages/verificar-documentacao.mjs` Expected: tudo OK. Olhe uma captura da página de arquitetura.
- [ ] **Step 6: Fazer o commit.**
```bash
git add docs/documentacao scripts/pages/verificar-documentacao.mjs
git commit -m "feat(pages): documentação em /documentacao/ com o tema do app e links antigos redirecionados"
```

---

### Task 8: Verificação final e entrega

**Files:**
- Modify: `README.md` (linha com os links do Pages: landing, apresentação e documentação), `docs/README.md` (link para a landing e a apresentação, se fizer sentido)

- [ ] **Step 1: Rodar tudo.** Run: `node --test tests/pages/ && node scripts/pages/verificar-deck.mjs && node scripts/pages/verificar-landing.mjs && node scripts/pages/verificar-documentacao.mjs` Expected: todos OK.
- [ ] **Step 2: Confirmar que o CI do repositório não quebrou.** `ruff check .` e `ruff format --check .` (scripts Python não foram tocados, mas o CI roda na raiz); `git diff --stat main` só mostra `docs/`, `scripts/` e `tests/pages/`, com o `.github/` intacto.
- [ ] **Step 3: Atualizar o `README.md`** com os três links e fazer o commit.
```bash
git add README.md docs/README.md
git commit -m "docs: links da landing, apresentação e documentação no Pages"
```
- [ ] **Step 4: Pedir revisão da branch inteira** (superpowers:requesting-code-review) e mostrar ao usuário as capturas finais. **Push e PR só com a confirmação do usuário.**
