# Capivara animada no frontend: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Transformar os 10 vídeos do Flow em WebPs transparentes que tocam uma vez e ligá-los às telas do frontend conforme o protótipo.

**Architecture:** Um pipeline local em `~/dev/socio-mascote/pipeline/` (Swift/AVFoundation extrai quadros; Python/Pillow/numpy recorta o fundo e exporta WebP) gera os assets. Uma página de simulação serve de portão de aprovação. No frontend, o patch existente (`Mascote.tsx`) recebe a lógica pura em `mascote-fonte.ts` (fontes por pose, cache do download) e reinicia o gesto a cada montagem via object URL.

**Tech Stack:** Swift (AVFoundation, só macOS), Python 3.14 do venv `~/dev/socio-mascote/.venv` (Pillow 13, numpy), React 18 + TS + Vite, Vitest (ambiente `node`).

**Spec:** `docs/superpowers/specs/2026-12-10-mascote-animado-design.md`

## Global Constraints

- Gesto toca **uma vez** (`loop=1` no WebP) e para no último quadro; nada de loop.
- Arte raster; nada vetorizado. Uma pose por tela.
- Fluidez: manter 24 fps; para caber no orçamento, reduzir resolução/qualidade antes de reduzir fps.
- Orçamento: ~600 KB por WebP de 4 s, ~1 MB por WebP de 8 s (relaxando, cadastro).
- `lendo` não tem vídeo: só PNG parado.
- `prefers-reduced-motion: reduce` → PNG parado, sempre.
- Nenhum download grande sem aprovação da usuária (modelo de segmentação, etc.).
- Nada é tocado no repositório antes da aprovação da simulação (fim da Task 3).
- Commits sem `Co-Authored-By: Claude` e sem "Generated with Claude Code". Sem push nem PR.
- Zip original: `/private/tmp/claude-503/s/032933166551/scratchpad/drive/arquivo` (pode ter sumido do scratchpad; se sumir, baixar de novo de `https://drive.usercontent.google.com/download?id=1_9FDiRb9SJSzX0jt_IEz6bRWLEbw9pfB&export=download&confirm=t`). Os nomes internos têm acentos quebrados: extrair com Python `zipfile`, não com `unzip`.

## Review Focus

1. **"Tarefa concluída" duas vezes seguidas:** o texto do aviso não muda, então o `<Mascote>` não remonta e o gesto não repete. Esperado: repete a cada conclusão. Teste/passo na Task 6.
2. **WebP não carrega (rede, 404):** esperado: fica o PNG parado, nunca imagem quebrada nem sumiço. Teste na Task 5 (`carregarAnimacao` rejeita e não fica em cache).
3. **Componente desmonta antes do download terminar:** esperado: sem `setState` após desmontar e sem object URL vazado. Passo na Task 5.
4. **Mesma pose duas vezes na mesma tela/sessão:** esperado: um download só, cada instância com seu próprio gesto. Teste na Task 5 (cache por URL).
5. **Borda do recorte tremendo entre quadros ou sombra do chão sobrando:** esperado: contorno estável. Verificação visual na Task 2 e na simulação.

---

### Task 1: Extrair quadros dos vídeos

**Files:**
- Create: `~/dev/socio-mascote/pipeline/extrair.swift`
- Create: `~/dev/socio-mascote/pipeline/mapa.json`
- Create: `~/dev/socio-mascote/pipeline/preparar.sh`
- Output: `~/dev/socio-mascote/pipeline/quadros/<pose>/0000.png …`

**Interfaces:**
- Produces: `quadros/<pose>/NNNN.png` (RGB, resolução nativa 1280×720, todos os quadros a 24 fps) e `mapa.json`.

- [ ] **Step 1: Escrever `mapa.json`** (pose → trecho único do nome do arquivo no zip):

```json
{
  "tablet": "Capivara_clicando_na_tela_tablet",
  "pasta": "Neutralizar_express",
  "acenando": "Generating_capybara_waving",
  "paciente": "Character_drinking_coffee",
  "relaxando": "Character_relaxing_in_water",
  "cadastro": "Character_swinging_arms",
  "lupa": "Corrigir_olhos",
  "leao": "Editar_imagem_sem_cortar",
  "quadro": "Man_writing_on_board",
  "comemorando": "retire_as_estrelas"
}
```

- [ ] **Step 2: `extrair.swift`** — uso `extrair <video.mp4> <dir-saida>`; `AVAssetReader` com saída de vídeo em BGRA, grava cada quadro como PNG `%04d.png`; imprime `frames=<n> fps=<f> size=<w>x<h>`. Compilar com `swiftc -O extrair.swift -o extrair`.
- [ ] **Step 3: `preparar.sh`** — extrai o zip com `python3 -I` + `zipfile` para `pipeline/videos/` (nomes saneados), e para cada pose de `mapa.json` acha o único vídeo cujo nome contém o trecho e roda `extrair`.
- [ ] **Step 4: Rodar e conferir**

Run: `cd ~/dev/socio-mascote/pipeline && ./preparar.sh && for d in quadros/*; do echo $d $(ls $d | wc -l); done`
Expected: 10 pastas; 96 quadros (±1) nas de 4 s, 192 (±1) em `relaxando` e `cadastro`.

### Task 2: Recortar fundo e exportar WebP

**Files:**
- Create: `~/dev/socio-mascote/pipeline/recortar.py`
- Create: `~/dev/socio-mascote/pipeline/verificar.py`
- Output: `~/dev/socio-mascote/pipeline/saida/<pose>.webp`

**Interfaces:**
- Consumes: `quadros/<pose>/*.png` (Task 1).
- Produces: `saida/<pose>.webp` — quadrado, RGBA, 24 fps (duração por quadro 42 ms; ajustar para somar a duração do vídeo), `loop=1`.
- CLI: `recortar.py <pose> [--lado 512] [--qualidade 80]`; `verificar.py` sem argumentos verifica todas as poses de `mapa.json` que tenham saída.

- [ ] **Step 1: Escrever `verificar.py`** com as asserções, por arquivo `saida/<pose>.webp`:
  - `im.is_animated` e `im.n_frames` == nº de quadros em `quadros/<pose>`;
  - `im.info['loop'] == 1`;
  - modo com alfa; primeiro quadro tem alfa 0 nos quatro cantos e alfa 255 no centro do bbox;
  - largura == altura;
  - tamanho do arquivo ≤ 600 KB (≤ 1 MB para `relaxando` e `cadastro`).
  Imprime `OK <pose> <KB>` ou `FALHA <pose>: <motivo>` e sai com código ≠ 0 se houver falha.
- [ ] **Step 2: Rodar `verificar.py` sem saída nenhuma** → Expected: falha (nenhum arquivo).
- [ ] **Step 3: Implementar `recortar.py`**, partindo de `handoff/scripts/recorte.py`:
  1. Cor de fundo por quadro: mediana das bordas (como em `recorte.py`).
  2. Máscara de fundo: flood fill a partir das bordas sobre `dist < limiar`; na faixa inferior (onde fica a sombra do chão) usar limiar maior, como o `near[860:]` do script original, mas proporcional à altura do vídeo.
  3. Estabilidade: alfa final de cada quadro = mediana das máscaras dos quadros t−1, t, t+1; depois `MinFilter(3)` e `GaussianBlur(1.2)`.
  4. Caixa única por pose: união dos bboxes de todos os quadros (alfa > 20), virada quadrada com margem de 16 px e base alinhada embaixo, igual para todos os quadros (o personagem não pode pular).
  5. Redimensionar para `--lado` (padrão 512) com LANCZOS; salvar com `save_all=True, loop=1, duration=…, quality=…, method=6, lossless=False`.
  6. Remover qualquer franja escura de letterbox (o vídeo `quadro` sem zoom não tem, mas cortar linhas pretas completas da borda se houver).
- [ ] **Step 4: Rodar só em `acenando`**, abrir o WebP no navegador (Chrome) sobre fundo branco e sobre `#ffb346`, conferir a borda e a sombra (Review Focus 5). Ajustar limiares.
- [ ] **Step 5: Rodar em todas as poses e verificar**

Run: `cd ~/dev/socio-mascote/pipeline && for p in $(python3 -I -c "import json;print(' '.join(json.load(open('mapa.json'))))"); do ../.venv/bin/python -I recortar.py $p; done && ../.venv/bin/python -I verificar.py`
Expected: 10 linhas `OK`. Se alguma estourar o orçamento: primeiro `--qualidade` (até 65), depois `--lado 384`.

Se o flood fill não der borda aceitável em alguma pose: parar e propor à usuária um modelo local de segmentação (com tamanho do download). Não baixar sem aprovação.

### Task 3: Página de simulação (portão de aprovação)

**Files:**
- Create: `~/dev/socio-mascote/simulacao/index.html`
- Create: `~/dev/socio-mascote/simulacao/gerar.py` (copia `saida/*.webp` e `recorte/*.png` para `simulacao/mascote/` e escreve a lista de tamanhos em `simulacao/tamanhos.json`)

**Interfaces:**
- Consumes: `pipeline/saida/<pose>.webp`, `recorte/<pose>.png`.

- [ ] **Step 1: `gerar.py`** e rodar.
- [ ] **Step 2: `index.html`** (estático, sem build): uma linha por pose com nome, tela, tamanho em KB e a animação sobre três fundos: creme `#fcf8ed`, cartão branco com borda, círculo `#ffd166` (como em `handoff/prototipo/Vazios.dc.html`). Botão "Repetir" por linha (recria a `<img>` com object URL novo; mesma técnica da Task 5) e "Repetir todas". `lendo` aparece com o PNG e a nota "sem vídeo".
- [ ] **Step 3: Servir e conferir no Chrome**

Run: `cd ~/dev/socio-mascote/simulacao && python3 -m http.server 8765`
Expected: as 11 poses visíveis; cada gesto toca uma vez e para; "Repetir" refaz o gesto.

- [ ] **Step 4: Mostrar à usuária e esperar aprovação.** Ajustes pedidos voltam para a Task 2. Não seguir para a Task 4 sem o "aprovado".

### Task 4: Branch e patch base

**Files:**
- Modify: repositório `~/dev/RES-IA-Challenge-2` (branch nova `mascote-capivara`)

- [ ] **Step 1: Criar a branch a partir do `main` atualizado**

Run: `cd ~/dev/RES-IA-Challenge-2 && git checkout main && git pull --ff-only && git checkout -b mascote-capivara`

- [ ] **Step 2: Aplicar o patch sem a linha de coautoria**

Run: `sed -e '/^Co-Authored-By:/d' -e '/^Claude-Session:/d' ~/dev/socio-mascote/handoff/mascote-capivara.patch > /private/tmp/claude-503/s/032933166551/scratchpad/mascote.patch && git am /private/tmp/claude-503/s/032933166551/scratchpad/mascote.patch`
Expected: `Applying: Adiciona a capivara do Sócio Digital nas páginas`; `git log -1 --format=%B` sem `Co-Authored-By`.

- [ ] **Step 3: Conferir a base**

Run: `cd frontend && npm run lint && npm test`
Expected: typecheck limpo; todos os testes passando.

- [ ] **Step 4: Commitar spec e plano**

```bash
git add docs/superpowers/specs/2026-12-10-mascote-animado-design.md docs/superpowers/plans/2026-12-10-mascote-animado.md
git commit -m "docs: design e plano da capivara animada"
```

### Task 5: Lógica do mascote (`mascote-fonte.ts`) e reinício do gesto

**Files:**
- Create: `frontend/src/components/mascote-fonte.ts`
- Modify: `frontend/src/components/Mascote.tsx`
- Test: `frontend/src/tests/mascote.test.ts`

**Interfaces:**
- Produces (`mascote-fonte.ts`):
  - `export type Pose = 'acenando' | 'lendo' | 'paciente' | 'tablet' | 'pasta' | 'relaxando' | 'lupa' | 'comemorando' | 'cadastro' | 'leao' | 'quadro';`
  - `export const ANIMADAS: readonly Pose[]` — todas menos `'lendo'`.
  - `export function fontesDaPose(pose: Pose, reduzirMovimento: boolean): { parado: string; animado: string | null }` — `parado` = `/mascote/<pose>.png`; `animado` = `/mascote/<pose>.webp` ou `null` se a pose não é animada ou se `reduzirMovimento`.
  - `export function carregarAnimacao(url: string, buscar?: (url: string) => Promise<Response>): Promise<Blob>` — cache por URL num `Map` de módulo; `buscar` padrão = `fetch`; resposta `!ok` rejeita; promessa rejeitada sai do cache.
  - `export function limparCacheAnimacoes(): void` — só para testes.
- `Mascote.tsx` reexporta `Pose` e mantém a API `Mascote({ pose, size, className, fallback })` e `EstadoVazio({ pose, children, className })`.

- [ ] **Step 1: Testes que falham** em `src/tests/mascote.test.ts`:

```ts
import { ANIMADAS, carregarAnimacao, fontesDaPose, limparCacheAnimacoes } from '../components/mascote-fonte';

beforeEach(() => limparCacheAnimacoes());

test('pose animada aponta para o webp', () => {
  expect(fontesDaPose('acenando', false)).toEqual({ parado: '/mascote/acenando.png', animado: '/mascote/acenando.webp' });
});
test('menos movimento fica no png', () => {
  expect(fontesDaPose('acenando', true).animado).toBeNull();
});
test('lendo não tem animação', () => {
  expect(ANIMADAS).not.toContain('lendo');
  expect(fontesDaPose('lendo', false).animado).toBeNull();
});
test('poses novas são animadas', () => {
  for (const p of ['cadastro', 'leao', 'quadro'] as const) expect(ANIMADAS).toContain(p);
});
test('mesma url baixa uma vez só', async () => {
  const buscar = vi.fn(async () => new Response(new Blob(['x'])));
  await Promise.all([carregarAnimacao('/a.webp', buscar), carregarAnimacao('/a.webp', buscar)]);
  expect(buscar).toHaveBeenCalledTimes(1);
});
test('falha não fica em cache', async () => {
  const buscar = vi.fn(async () => new Response(null, { status: 404 }));
  await expect(carregarAnimacao('/b.webp', buscar)).rejects.toThrow();
  await expect(carregarAnimacao('/b.webp', buscar)).rejects.toThrow();
  expect(buscar).toHaveBeenCalledTimes(2);
});
```

- [ ] **Step 2: Rodar** — `npm test -- mascote` → Expected: FAIL (módulo não existe).
- [ ] **Step 3: Implementar `mascote-fonte.ts`** com as assinaturas acima.
- [ ] **Step 4: Rodar** — `npm test -- mascote` → Expected: PASS.
- [ ] **Step 5: Reescrever `Mascote`** usando `fontesDaPose`:
  - Renderiza a `<img>` com `parado` imediatamente (é o quadro inicial do vídeo, então a troca não "pula").
  - Se `animado`, num `useEffect([pose, reduzir])`: `carregarAnimacao(animado)` → `URL.createObjectURL(blob)` → troca o `src`; no cleanup marca cancelado, e revoga o object URL (Review Focus 3). Falha do download: fica no PNG (Review Focus 2).
  - `onError` da `<img>` só aciona o `fallback` quando o PNG falha.
  - Como cada montagem cria um object URL novo, o gesto recomeça sempre que o componente monta.
- [ ] **Step 6: Typecheck e testes** — `npm run lint && npm test` → Expected: limpo, todos passando.
- [ ] **Step 7: Commit**

```bash
git add src/components/mascote-fonte.ts src/components/Mascote.tsx src/tests/mascote.test.ts
git commit -m "feat(mascote): capivara faz o gesto uma vez a cada vez que aparece"
```

### Task 6: Ligar as poses às telas e publicar os assets

**Files:**
- Modify: `frontend/src/pages/Empresas.tsx` (pose `acenando` → `cadastro` no "Cadastre sua empresa")
- Modify: `frontend/src/pages/Fiscal.tsx` (estado vazio `lupa` → `leao`)
- Modify: `frontend/src/pages/Tarefas.tsx` (estado vazio `lupa` → `quadro`; aviso de conclusão)
- Modify: `frontend/src/index.css` (círculo da marca atrás da capivara no `.estado-vazio`, como em `Vazios.dc.html`)
- Create: `frontend/public/mascote/<pose>.png` (11, de `~/dev/socio-mascote/recorte/`) e `<pose>.webp` (10, de `pipeline/saida/`)
- Modify: `frontend/public/mascote/README.md` (lista de poses, telas, como regenerar com o pipeline)

**Interfaces:**
- Consumes: `Mascote`, `EstadoVazio`, `Pose` (Task 5).

- [ ] **Step 1: Copiar os assets** e conferir: `ls public/mascote/*.png | wc -l` → 11; `ls public/mascote/*.webp | wc -l` → 10.
- [ ] **Step 2: Trocar as poses** em Empresas, Fiscal e Tarefas como listado acima. Biblioteca e histórico do assistente continuam com `lupa`; Dashboard com `relaxando`; Landing `tablet`; AccessCover `pasta`; OperationProgress `lendo`/`paciente`.
- [ ] **Step 3: Aviso repetido (Review Focus 1)** — em `Tarefas.tsx`, guardar um contador junto com o aviso (`const [noticeKey, setNoticeKey] = useState(0)`, incrementado em `edited`) e usar `key={noticeKey}` no `<Mascote pose="comemorando">`, para remontar a cada conclusão.
- [ ] **Step 4: CSS do círculo** — `.estado-vazio .mascote` sobre um círculo `var(--palette-honey)` (ou cor da marca do protótipo), proporcional ao tamanho da imagem; conferir nos dois temas (`original` e `azul-areia`).
- [ ] **Step 5: Verificação completa** — `npm run lint && npm test && npm run build` → Expected: tudo limpo.
- [ ] **Step 6: Conferir no Chrome** com `npm run dev` (API local rodando): Landing, Acesso, Assistente (boas-vindas e consulta), Visão geral vazia, Cadastro, Biblioteca sem resultado, Situação fiscal vazia, Tarefas vazia e concluir duas tarefas seguidas. Cada gesto toca uma vez; com "reduzir movimento" do macOS ligado, tudo parado.
- [ ] **Step 7: Commit**

```bash
git add public/mascote src/pages/Empresas.tsx src/pages/Fiscal.tsx src/pages/Tarefas.tsx src/index.css
git commit -m "feat(mascote): animações da capivara em cada tela do protótipo"
```

- [ ] **Step 8: Parar.** Nada de push nem PR; avisar a usuária que a branch está pronta.
