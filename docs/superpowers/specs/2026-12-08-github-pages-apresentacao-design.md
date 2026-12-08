# GitHub Pages: landing, apresentação e documentação — design

Data: 08/12/2026 · Branch: `feat/pages-apresentacao`

## Intenção

O GitHub Pages do projeto (https://ingrdsoares.github.io/RES-IA-Challenge-2/) hoje é só o Docsify com o tema padrão `vue.css`. Ele funciona como documentação, mas não como vitrine. Queremos um Pages bonito e apresentável, **prioritariamente para a banca da residência** e, em segundo plano, para quem chega pelo GitHub.

Referência de formato: o confereAI (https://confere-ai-chi.vercel.app/ e `/presentation/`, em especial o slide #17, "Pontuações dos modelos"). Ele tem landing, apresentação em HTML navegável pelo teclado e app. **O estilo visual não é o do confereAI: é o da nossa aplicação** (frontend React do Sócio Digital).

## Metas

- Uma apresentação em HTML em `/apresentacao/`, que a banca possa assistir projetada, navegar pelo teclado e baixar em PDF.
- Uma landing curta na raiz, que contextualiza o projeto e leva à apresentação, à documentação e ao GitHub.
- A documentação atual continua acessível, em `/documentacao/`, com as cores do app.
- A apresentação e a landing parecem uma extensão do próprio app.

## Não metas

- Não é o app. Nada de login, chamadas à API ou demonstração ao vivo dentro do Pages.
- Não reescrever o conteúdo da documentação nem mover arquivos `.md`.
- Não ter build. Nada de React, Vite ou npm para o Pages.

## Antimetas (falha mesmo funcionando)

- Quebrar links da documentação que a banca ou o README já usam.
- Apresentar números desatualizados como se fossem finais.
- Visual que não lembre o app, como um template genérico ou o look do confereAI.
- Maquiar métricas. As diretrizes (`docs/entrega/DIRETRIZES_E_CHECKLIST_ENTREGAS.md`, seção 4) pedem transparência técnica perante a banca.

## Restrições

- O workflow `.github/workflows/pages.yml` publica a pasta `docs/` inteira como raiz do site a cada push na `main`. Isso continua assim: o novo site vive dentro de `docs/`.
- O site é servido no subcaminho `/RES-IA-Challenge-2/`, então todos os caminhos devem ser relativos.
- Páginas estáticas: HTML, CSS e JS puros. Bibliotecas por CDN são aceitáveis; o Docsify e o Mermaid já vêm por CDN.

## Abordagens consideradas

| | Abordagem | Troca |
|---|---|---|
| **A (escolhida)** | Landing na raiz, apresentação em `/apresentacao/` e Docsify em `/documentacao/` | Atende os dois públicos; é a maior das três |
| B | Só a apresentação na raiz e a documentação em `/docs/` | Mais rápida, mas quem chega pelo GitHub cai num slide 1 sem contexto |
| C | Só um tema novo para o Docsify | Barata, mas continua parecendo documentação e não resolve a banca |

O grupo escolheu A. A ordem de construção é a apresentação primeiro, depois a landing, depois a mudança da documentação.

**Entrega:** há folga até a banca, então as três partes vão num **PR único** a partir de `feat/pages-apresentacao`. O site só publica quando o PR entra na `main`.

## Identidade visual (decidida: a do app)

Fonte: `frontend/src/tokens.css` e `frontend/DESIGN-SYSTEM.md`, tema `original`. Os tokens são copiados para um CSS compartilhado do Pages (`docs/assets/tokens.css`), com o mesmo nome de variável do app.

| Papel | Valor |
|---|---|
| Fundo | creme `#fcf8ed` |
| Texto, títulos e faixas escuras | azul-petróleo `#073b4c` |
| Botão principal e marca | damasco `#ffb346`, hover laranja `#ff9f1c`, texto azul-petróleo |
| Destaque e item ativo | mel `#ffd166` |
| Informativo e links | azul `#118ab2`; superfícies a ~11% sobre branco (`color-mix`) |
| Cartões | branco, borda `color-mix(navy 18%, white)`, raio 14 px (painel) e 8 px (controle) |

- *Decisão minha:* **a apresentação funciona sem internet.** A fonte Plus Jakarta Sans fica em `docs/assets/fonts/` (woff2, licença OFL), os ícones Lucide vão como SVG embutido e os QR codes como SVG estático. A apresentação não usa CDN. A documentação continua usando o Docsify por CDN, porque ele já depende disso hoje.
- **Tipografia:** Plus Jakarta Sans, títulos em peso 650 com `letter-spacing: -0.065em`, como o "Sua rotina fiscal, em ordem." da landing do app (`frontend/src/pages/landing.css`).
  - *Decisão minha:* o app declara essa fonte, mas não a carrega; ela cai para Segoe UI ou system-ui. No Pages ela é carregada de `docs/assets/fonts/`, para ficar igual em qualquer máquina de projeção, mesmo offline.
- **Linguagem visual:** a "pasta fiscal" (aba amarela com papel branco), selos de status no estilo "Declarado"/"Pendente", ícones de traço fino (Lucide, por CDN ou SVG embutido) e faixas inteiras em azul-petróleo alternando com o creme.
- **Logo:** o símbolo de camadas sobre quadrado damasco, como no app. Extrair o SVG do componente de marca do frontend.

## As partes

### 1. Apresentação (`docs/apresentacao/`)

O tamanho não é restrição: o grupo corta o que não couber. Roteiro aprovado como ponto de partida; **deve mudar depois**, então o conteúdo precisa ser fácil de editar (ver "Facilidade de edição").

| Bloco | Slides |
|---|---|
| Abertura | 1 Capa · 2 Problema (MEI e a burocracia fiscal) · 3 Personas (Carlos, Mariana, Rafael; em `docs/projeto/definicao-projeto.md` §5) |
| Solução | 4 O Sócio Digital · 5 O que ele faz (assistente, biblioteca de normas, situação fiscal, tarefas, simulação; tabela no `README.md`) · 6 Demo: capturas do app numa moldura de navegador |
| Como funciona | 7 Arquitetura (diagrama redesenhado nas cores do app) · 8 Dados: 155.781 trechos e de onde vêm · 9 RAG: busca híbrida, reranker e busca planejada · 10 Guardrails e citação verificável |
| Resultados | 11 Metas atingidas (no formato do slide #17 do confereAI) · 12 Como medimos (81 perguntas × 3 repetições) |
| Engenharia | 13 MLOps: CI, DVC, Langfuse · 14 Segurança e LGPD (envio de dados à DeepSeek declarado) |
| Fechamento | 15 Limites e próximos passos · 16 Equipe e papéis (`docs/projeto/equipe.md`) · 17 Acesse (QR codes para o Pages e o GitHub) |
| Apêndice | slides extras alcançados por atalho, com botão "Voltar" |

Cada bloco tem uma cor de etiqueta, para o grupo dividir a fala entre apresentadores.

**Comportamento:**
- Um slide por tela em 16:9, que escala para caber na janela sem barra de rolagem.
- Setas ← → (e PageUp/PageDown, espaço) navegam. Cada slide tem um endereço `#n`, então recarregar a página ou abrir um link volta ao mesmo slide.
- `F` liga a tela cheia. `?` mostra a lista de atalhos.
- *Decisão minha:* `M`, `A` e `G` saltam para os slides principais de métricas, arquitetura e guardrails e guardam de onde se saiu. `Backspace` ou o botão "Voltar" retorna. O apêndice começa com um slide só, a tabela completa de métricas (todas as linhas de `metricas.js`, com conjunto e data); outros slides de apêndice ficam a critério do grupo.
- Rodapé discreto com bloco, número do slide (`n / total`) e dica de teclas.
- **PDF:** CSS de impressão com um slide por página 16:9, para salvar pelo "Imprimir → Salvar como PDF" do navegador.
  - *Decisão minha:* `scripts/gerar-pdf-apresentacao.mjs` (Playwright com o Chrome instalado) gera `docs/apresentacao/socio-digital-apresentacao.pdf` com um comando.
  - O link "Baixar PDF" só aparece quando `provisorio` for `false`, para não circular um PDF com números provisórios.
  - O grupo gera e commita o PDF depois de pôr os números finais.
- Animações sutis de entrada por slide (CSS), desligadas com `prefers-reduced-motion`.

**Slide de metas (11).** Grade de cartões, um por métrica. Cada cartão mostra:
- selo de status;
- valor grande;
- nome da métrica;
- barra com a posição do valor e uma marca na meta;
- linha "meta ≥ X" ou "meta ≤ X".

Métricas: as da tabela oficial (`docs/avaliacao/metricas-avaliacao-rag.md`): citação suportada, Recall@8 e MRR@8 lenientes, artigo esperado, recusa fora do acervo, recusa indevida, esclarecimento correto, latência mediana e p95.

### 2. Dados das métricas: um arquivo só

**Os números do repositório estão defasados; na versão final todas as metas estão atingidas.** Os números ficam num arquivo só, `docs/assets/metricas.js` (`window.METRICAS = {...}`), lido pela apresentação e pela landing. *Decisão minha:* script em vez de JSON, para funcionar também abrindo o HTML por `file://`, sem `fetch`. A conversa falava em `metricas.json`; o papel é o mesmo.

```js
window.METRICAS = {
  "atualizado_em": "AAAA-MM-DD",
  "provisorio": true,
  "conjunto": "teste_ampliado (81 perguntas × 3)",
  "metricas": [
    { "id": "citacao", "nome": "Citação suportada", "valor": 0.962, "meta": 0.95,
      "sentido": "maior", "formato": "percentual" },
    { "id": "latencia", "nome": "Latência mediana", "valor": 6.6, "meta": 7,
      "sentido": "menor", "formato": "segundos" }
  ]
};
```

- O selo "meta atingida" é **calculado** (`valor` contra `meta`, conforme `sentido`), nunca escrito à mão. Se algum valor ficar abaixo da meta, o cartão mostra "abaixo da meta" em vez de esconder a métrica.
- Enquanto `provisorio` for `true`, os cartões mostram uma faixa "valores provisórios: a atualizar".
- *Decisão minha:* os valores iniciais vêm da tabela "Conjunto final" da descrição do PR #70 (aberto, ainda fora da `main`; a coluna "+ paralelo", de 07/12), que tem todas as métricas na versão leniente: Recall@8 0,771, MRR@8 0,667, artigo esperado 0,897, citação suportada 0,962, recusa indevida 6/183, latência mediana 6,6 s e p95 12,9 s. Recusa fora do acervo e esclarecimento correto vêm do PR #66 (27/30 e 28/30). **Não usar** a tabela de `docs/avaliacao/metricas-avaliacao-rag.md`, que está mais defasada. O grupo substitui tudo pelos valores finais.
- *Decisão minha:* uma métrica com `"valor": null` aparece como "N/D · sem medição", em cinza, sem barra. Ela não é escondida nem bloqueia a publicação, para não maquiar.

### 3. Landing (`docs/index.html`)

Curta, no estilo da landing do app:

- **Cabeçalho:** logo, âncoras (O que faz, Como funciona, Resultados, Equipe) e o botão principal "Ver apresentação".
- **Hero:** "Sua rotina fiscal, em ordem." (frase do app), subtítulo do README, captura `docs/media/assistente-fiscal.png` dentro da moldura "pasta fiscal" e os botões **Ver apresentação**, **Documentação** e **GitHub**. Selo "Residência em IA · Grupo 08".
- **01 O que faz:** os cinco recursos, em cartões com ícone.
- **02 Como funciona:** faixa azul-petróleo com o fluxo pergunta → busca no acervo → resposta citada, em 3 ou 4 passos.
- **03 Resultados:** os mesmos cartões de métrica, lidos de `metricas.js`.
- **04 Equipe:** nomes e papéis.
- **Rodapé:** aviso de que é protótipo acadêmico e as respostas são informativas, mais os links.

### 4. Documentação (`docs/documentacao/index.html`)

- O shell do Docsify sai de `docs/index.html` e vai para `docs/documentacao/index.html`, com `basePath: '../'`, para ler os `.md` onde estão. `docs/README.md` continua sendo a home da documentação. Nenhum `.md` muda de lugar.
- **Redirecionamento:** se a landing for aberta com um hash no formato Docsify (`#/...`), ela redireciona na hora para `documentacao/#/...`. Links antigos como `/#/arquitetura/arquitetura` continuam funcionando.
- **Tema:** CSS por cima do `vue.css`, com `--theme-color` azul, sidebar azul-petróleo, fonte Plus Jakarta Sans e link de volta para a landing.
- Conferir se `_sidebar.md` e os links relativos dentro dos `.md` funcionam com o `basePath`. Imagens de `docs/media/` precisam aparecer.

### Facilidade de edição

O roteiro vai mudar. Cada slide é um bloco `<section class="slide" data-bloco="...">` num único `docs/apresentacao/index.html`, com HTML semântico e classes de layout reutilizáveis (capa, título com texto, duas colunas, grade de cartões, imagem grande, diagrama). Para adicionar, remover ou reordenar um slide, basta mover a `<section>`, e a numeração e o total são calculados pelo JS. Um comentário no topo do arquivo explica isso.

## Estrutura de arquivos

```
docs/
  index.html                  landing (substitui o shell do Docsify)
  assets/tokens.css           tokens copiados do app
  assets/site.css             componentes compartilhados (botões, cartões, selos, pasta fiscal)
  assets/metricas.js          números da banca (window.METRICAS)
  assets/metricas-cards.js    renderiza os cartões de métrica (usado pela landing e pela apresentação)
  assets/img/                 logo, QR codes, capturas extras
  assets/fonts/               Plus Jakarta Sans (woff2)
  apresentacao/index.html     deck
  apresentacao/deck.css
  apresentacao/deck.js        navegação, hash, atalhos, escala
  apresentacao/socio-digital-apresentacao.pdf
  documentacao/index.html     Docsify com basePath '../'
  documentacao/tema.css
```

## Verificação

- Abrir as três páginas por um servidor local que sirva `docs/` num subcaminho, simulando `/RES-IA-Challenge-2/`. Conferir caminhos relativos, imagens e fontes.
- Capturas com o Playwright (o frontend já tem; usar o Chrome instalado) em 1440×900 e 1920×1080 para a apresentação, e em 1440 e 390 de largura para a landing.
- Apresentação: setas, hash `#n` ao recarregar, atalhos, tela cheia e impressão em PDF com um slide por página.
- Documentação: abrir três páginas `.md` diferentes, a busca, um diagrama Mermaid e um link antigo `/#/...` pela raiz.
- Contraste AA no texto. O texto sobre damasco e mel é azul-petróleo, como no app.

## Fica com quem constrói

- O texto de cada slide, a partir da documentação existente (cite a fonte no comentário HTML do slide).
- O desenho do diagrama de arquitetura (SVG ou HTML/CSS), a partir de `docs/arquitetura/arquitetura.md` e `docs/arquitetura/diagramas/`.
- Quais capturas usar no slide de demo (`docs/media/`, `docs/media/pr-37/`, `pr-38/`); pode capturar telas novas da landing do app via Vite.
- Os detalhes de animação e o layout fino dos slides.
- A biblioteca de QR code (gerar estático como SVG é preferível a gerar em tempo de execução).
