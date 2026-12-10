# Capivara animada no frontend

Data: 10/12/2026 · Tamanho: mudança média (preparo das imagens + integração no frontend)

## Intenção

Levar a capivara do protótipo (`~/dev/socio-mascote/handoff/prototipo`) para o frontend real, usando as
animações geradas no Google Flow (zip do Drive, 13 vídeos) no lugar das poses paradas. A capivara dá
personalidade às telas e suaviza estados vazios, de espera e de conquista.

## Decisões da usuária

- Em cada tela a capivara **faz o gesto uma vez** ao aparecer e **para no último quadro**. Nada de loop.
- Formato: **WebP animado** com transparência. three.js descartado (os vídeos são 2D; não há modelo 3D).
- Regras já vigentes: arte raster, uma pose por tela, animação fluida, mostrar simulação antes de mexer no
  site, não publicar no GitHub sem pedido, sem coautoria do Claude nos commits.

## Decisões do Claude (aceitas ao seguir, corrigíveis)

- Nas poses com duas versões (pasta, lupa, quadro) usar a **sem zoom**: corpo inteiro, como as demais; o
  quadro com zoom tem faixa preta.
- **lendo** (consulta em andamento) fica com o PNG parado até existir vídeo próprio; não reaproveitar o do tablet.
- Simulação local aprovada antes de tocar o repositório.

## Mapeamento

| Pose | Tela | Vídeo de origem (zip) |
|---|---|---|
| tablet | Landing | `Capivara_clicando_na_tela_tablet` |
| pasta | Acesso (AccessCover) | `Neutralizar_expressão_dela_inici…` |
| acenando | Assistente, boas-vindas | `Generating_capybara_waving_anima…` |
| lendo | Assistente, consultando | — (PNG parado) |
| paciente | Assistente, demorando | `Character_drinking_coffee_drowsily` |
| relaxando | Visão geral sem pendências | `Character_relaxing_in_water` (8 s) |
| cadastro | Cadastro da empresa | `Character_swinging_arms` (8 s) |
| lupa | Buscas sem resultado (Biblioteca, Histórico) | `Corrigir_olhos_e_óculos_em` |
| leao | Situação fiscal vazia | `Editar_imagem_sem_cortar_partes` |
| quadro | Tarefas e obrigações vazias | `Man_writing_on_board` |
| comemorando | Tarefa concluída | `retire_as_estrelas_da_animação` |

Conferir cada correspondência na simulação (os nomes do Flow não descrevem bem o conteúdo).

## Abordagens consideradas

1. **WebP animado tocando uma vez (escolhida).** `<img>` simples, cabe no componente `Mascote` do patch,
   PNG parado para `prefers-reduced-motion`. Cuidado: fazer o gesto recomeçar quando a tela monta de novo.
2. Sequência de quadros em `<canvas>` controlada por JS. Controle total (pausar, repetir no hover), mais código
   e arquivos maiores. Só se houver interação.
3. three.js. Sem modelo 3D, viraria uma textura plana com custo de biblioteca e WebGL. Descartada.

Descartadas também: vídeo com alfa (sem encoder aqui, Safari fraco) e vídeo com fundo + `mix-blend-mode`
(quebra sobre os círculos coloridos da marca).

## Como fica

### Preparo das imagens (fora do repositório, em `~/dev/socio-mascote/`)

- Extrair todos os quadros (24 fps) com AVFoundation (não há ffmpeg); descartar o áudio.
- Remover o fundo creme e a sombra quadro a quadro. Começar pelo flood fill de `handoff/scripts/recorte.py`,
  com recorte estável entre quadros (sem tremor na borda). Se a borda ficar ruim, propor um modelo local de
  segmentação e **pedir aprovação antes do download**.
- Recortar todos os quadros de uma pose com a mesma caixa (o personagem não pode "pular" no enquadramento),
  quadrada, e redimensionar para cerca de 2× o maior tamanho exibido.
- Exportar `<pose>.webp` animado, transparente, tocando uma vez (`loop=1`). Meta: ~600 KB nos de 4 s, ~1 MB nos
  de 8 s; reduzir resolução ou qualidade antes de reduzir fps (a fluidez é requisito).
- PNG parado `<pose>.png`: manter os de `recorte/` (são o quadro inicial que foi para o Flow).

### Simulação (portão de aprovação)

Página local estática em `~/dev/socio-mascote/simulacao/` com cada animação sobre os três fundos reais
(creme `--surface-page`, cartão branco, círculo com cor da marca), botão de repetir e o tamanho de cada
arquivo. Verificação no Chrome da usuária, se necessário. Só depois da aprovação, mexer no repositório.

### Frontend (branch `mascote-capivara`)

- Aplicar `handoff/mascote-capivara.patch` (aplica limpo no `main` atual), removendo a linha
  `Co-Authored-By` da mensagem.
- `Mascote.tsx`: incluir `cadastro`, `leao`, `quadro` em `Pose`; `ANIMADAS` = todas exceto `lendo`.
  Gesto recomeça a cada montagem (por exemplo, baixar o WebP uma vez como blob e criar um object URL por
  montagem, sem baixar de novo). Manter fallback e `prefers-reduced-motion`.
- Ligar as poses novas: `cadastro` no cadastro da empresa, `leao` na Situação fiscal vazia, `quadro` em Tarefas
  vazias, conforme o protótipo.
- Copiar PNGs e WebPs para `frontend/public/mascote/`; atualizar `public/mascote/README.md`.
- Testes: unitário do `Mascote` (reduced motion → PNG; erro → fallback; pose animada → WebP); typecheck,
  `npm test` e `npm run build` passando.

## Fora do escopo

Loop, interação no hover, three.js, vídeo para `lendo`, abrir PR ou dar push (só quando a usuária pedir).

## Deixado para quem implementa

Limiar do recorte, tamanho final em px, qualidade do WebP, detalhe da técnica de reinício do gesto,
posicionamento fino em cada tela conforme o protótipo.
