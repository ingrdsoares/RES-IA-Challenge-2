# Busca planejada no `/rag/query`: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Nas perguntas que não citam norma, uma chamada curta ao DeepSeek deduz normas, artigos e consultas reformuladas. Os resultados dessas buscas entram nos candidatos do reranker.

**Architecture:** `LocalModels.plano_busca` faz uma chamada JSON, no molde de `dados_faltantes`, e devolve um `PlanoBusca` já validado pelos parsers de `app/normas.py`. `RagService` só pede o plano com a flag ligada e sem norma citada. A função `buscar_planejados` (em `app/rag.py`) roda as buscas do plano, e `_contexto` soma o resultado aos candidatos antes do reranker. O script de recuperação ganha a camada `plano_rerank`, que usa a mesma função.

**Tech Stack:** Python 3.12, FastAPI, qdrant-client (`:memory:` nos testes), httpx `MockTransport`, pytest, Langfuse (prompts com label `production`).

**Spec:** `docs/superpowers/specs/2026-12-05-busca-planejada-design.md`

## Global Constraints

- O LLM é só a API do DeepSeek, com temperatura 0 (`app.llm_client.chat` já fixa a temperatura).
- Flag `BUSCA_PLANEJADA` (`Settings.busca_planejada: bool = False`), com padrão `false` nos dois compose e no `.env.example`.
- Prompt novo `rag/plano-busca`, sem variáveis; a pergunta vai na mensagem `user`, como em `rag/clarification`.
- Limites do plano: até 3 normas, 4 artigos e 3 consultas. `max_tokens=300`, `timeout=10`.
- Qualquer falha do plano (erro de rede, timeout, JSON inválido) devolve um plano vazio, e a consulta segue como hoje. `PromptUnavailable` continua subindo, como em `dados_faltantes`.
- O plano só roda quando `chaves_normas(pergunta)` e `artigos_citados(pergunta)` vêm vazios.
- Normas e artigos do plano entram nos **candidatos**, nunca nos `citados`. As `ausentes` do plano são descartadas. Os artigos do plano passam por `score_threshold`.
- O reranker ordena pela pergunta original.
- `_tentar_ampliado` reaproveita o mesmo plano, sem nova chamada.
- Span `rag.plano` no Langfuse, com o plano no metadata.
- Nunca imprimir nem commitar segredos de `backend/.env.prod`, `backend/.env` ou `.dvc/config.local`.
- **Publicar `rag/plano-busca` no Langfuse compartilhado espera o ok explícito do Lucas** (Task 4).
- Não fazer push na `main` nem merge de PR. Esta branch (`feat/busca-planejada`) fica empilhada sobre o PR #67.

## Review Focus

1. **Plano cita norma que não está na base.** A resposta não pode ganhar o aviso "norma ausente". O teste fica na Task 2: `test_plano_nao_gera_aviso_de_norma_ausente`.
2. **Plano com lixo** (campos que não são lista, norma que não é norma, consulta vazia ou igual à pergunta). Esses itens são descartados sem erro. O teste fica na Task 1: `test_plano_busca_descarta_itens_invalidos`.
3. **Pergunta que cita norma ou artigo.** O plano não é chamado. O teste fica na Task 2: `test_plano_nao_roda_com_norma_citada`.
4. **Flag desligada.** O plano nunca é chamado, e `ready()` não exige o prompt novo, para a produção atual não quebrar se o prompt não estiver publicado. O teste fica na Task 2: `test_flag_desligada_nao_chama_plano_nem_exige_prompt`.
5. **Artigo do plano com score abaixo do limiar.** Fica fora dos candidatos. O teste fica na Task 2: `test_artigo_planejado_abaixo_do_limiar_sai`.

---

### Task 1: `LocalModels.plano_busca`, flag e prompt no catálogo

**Files:**
- Modify: `backend/api/app/config.py` (perto de `retry_recusa`)
- Modify: `backend/api/app/models.py`
- Modify: `backend/api/prompt_catalog.json`
- Modify: `backend/compose.yaml` (2 blocos, ao lado de `RETRY_RECUSA`), `backend/compose.prod.yaml`, `backend/.env.example`
- Test: `backend/api/tests/test_models.py`, `backend/api/tests/test_config.py`

**Interfaces:**
- Produces:
  - `Settings.busca_planejada: bool = False`
  - `@dataclass(frozen=True) class PlanoBusca` em `app/models.py`, com `normas: tuple[str, ...] = ()`, `artigos: tuple[tuple[str, str], ...] = ()`, `consultas: tuple[str, ...] = ()` e a propriedade `vazio -> bool`.
  - `PLANO_VAZIO = PlanoBusca()`
  - `LocalModels.plano_busca(self, question: str) -> PlanoBusca`

- [ ] **Step 1: Escrever os testes que falham** em `tests/test_models.py`, reusando `_deepseek` e `_openai`, que já existem no arquivo.

```python
def test_plano_busca_le_normas_artigos_e_consultas():
    resposta = json.dumps({
        "normas": ["LC 87/1996", "CTN"],
        "artigos": ["art. 12 da LC 87/1996"],
        "consultas": ["fato gerador do ICMS na importação"],
    })
    plano = _deepseek(lambda r: _openai(resposta)).plano_busca("Quando o ICMS incide na importação?")
    assert plano.normas == ("lc:87", "lei:5172")
    assert plano.artigos == (("lc:87", "12"),)
    assert plano.consultas == ("fato gerador do ICMS na importação",)


def test_plano_busca_descarta_itens_invalidos():
    pergunta = "Quando o ICMS incide?"
    resposta = json.dumps({
        "normas": ["a lei do ICMS", "LC 87/1996", "LC 87", "LC 116", "Lei 9.430", "Lei 9.249"],
        "artigos": "art. 12 da LC 87",
        "consultas": ["", pergunta, " base do ICMS ", "a", "b", "c"],
    })
    plano = _deepseek(lambda r: _openai(resposta)).plano_busca(pergunta)
    assert plano.normas == ("lc:87", "lc:116", "lei:9430")  # sem repetir, no máximo 3
    assert plano.artigos == ()
    assert plano.consultas == ("base do ICMS", "a", "b")


@pytest.mark.parametrize("conteudo", ["não é json", "", json.dumps(["LC 87"])])
def test_plano_busca_vazio_quando_resposta_invalida(conteudo):
    assert _deepseek(lambda r: _openai(conteudo)).plano_busca("Pergunta?").vazio


def test_plano_busca_vazio_quando_api_falha():
    assert _deepseek(lambda r: httpx.Response(500, json={})).plano_busca("Pergunta?").vazio
```

Em `tests/test_config.py`: `test_busca_planejada_desligada_por_padrao`, com `assert Settings().busca_planejada is False`.

- [ ] **Step 2: Rodar e ver falhar**

Run: `cd backend/api && python -m pytest tests/test_models.py -k plano_busca tests/test_config.py -k busca_planejada -q`
Expected: FAIL (`AttributeError: 'LocalModels' object has no attribute 'plano_busca'`).

- [ ] **Step 3: Implementar**

- **`config.py`:** `busca_planejada: bool = False`, com o comentário: "Pergunta sem norma citada ganha uma chamada ao modelo que deduz normas, artigos e consultas; os achados entram nos candidatos do reranker."
- **`models.py`:**
  - `_FORMATO_PLANO`: objeto com `normas` (array de string, `maxItems` 3), `artigos` (array de string, `maxItems` 4) e `consultas` (array de string, `maxItems` 3), os três em `required`.
  - `plano_busca`: segue `dados_faltantes` (mesma lista de exceções que viram plano vazio; `PromptUnavailable` sobe), com `max_tokens=300`, `timeout=10`, `schema=_FORMATO_PLANO` e `num_ctx=2048`.
  - Leitura de cada campo: se não for lista, vira vazio.
    - `normas`: `chaves_normas(str(item))` em cada item, sem repetir, até 3.
    - `artigos`: `artigos_citados(str(item))` em cada item, sem repetir, até 4.
    - `consultas`: `str(item).strip()`, descartando vazias e iguais à pergunta (comparação com `strip().casefold()`), até 3.
  - Telemetria: envolver a chamada e a leitura em `with observation("rag.plano") as span:` e, no fim, `update_observation(span, metadata={"plano": {"normas": [...], "artigos": [...], "consultas": [...]}})`. Importar `observation` e `update_observation` de `app.prompt_management`, e `chaves_normas` e `artigos_citados` de `app.normas`.
- **`prompt_catalog.json`:** chave `"rag/plano-busca"`, com este texto exato:

  > Você ajuda a encontrar a base legal de perguntas tributárias de pequenas empresas brasileiras. Para a pergunta do usuário, indique as normas que provavelmente a respondem (escreva como "LC 123/2006", "LC 87/1996", "LC 116/2003", "Lei 9.249/1995", "Lei 9.430/1996", "CTN", "EC 132/2023", "Resolução CGSN 140/2018"), os artigos mais prováveis no formato "art. N da <norma>" e até 3 consultas curtas reescritas com o vocabulário dessas normas. Indique só o que tiver boa chance de estar certo; na dúvida, deixe a lista vazia. Responda só com JSON: {"normas": [...], "artigos": [...], "consultas": [...]}, com no máximo 3 normas, 4 artigos e 3 consultas.

- **Compose e `.env.example`:**
  - `BUSCA_PLANEJADA: ${BUSCA_PLANEJADA:-false}` ao lado de cada `RETRY_RECUSA` (3 lugares).
  - `BUSCA_PLANEJADA=false` no `.env.example`.

- [ ] **Step 4: Rodar e ver passar**

Run: `cd backend/api && python -m pytest tests/test_models.py tests/test_config.py -q`
Expected: todos passam.

- [ ] **Step 5: Commit**

```bash
git add backend/api/app/config.py backend/api/app/models.py backend/api/prompt_catalog.json backend/compose.yaml backend/compose.prod.yaml backend/.env.example backend/api/tests/test_models.py backend/api/tests/test_config.py
git commit -m "feat(rag): plano de busca deduzido pelo modelo, atrás da flag BUSCA_PLANEJADA"
```

---

### Task 2: plano na busca do `RagService`

**Files:**
- Modify: `backend/api/app/rag.py`
- Test: `backend/api/tests/test_busca_planejada.py` (novo)

**Interfaces:**
- Consumes: `PlanoBusca` e `PLANO_VAZIO` (Task 1); `models.plano_busca(question) -> PlanoBusca`.
- Produces:
  - `buscar_planejados(store: VectorStore, models: LocalModels, vector: list[float], plano: PlanoBusca, limiar: float) -> list[Source]`, função de módulo em `app/rag.py`. A Task 3 também a usa.
  - `RagService._plano(self, question: str) -> PlanoBusca`
  - `_contexto(self, question, vector, plano: PlanoBusca = PLANO_VAZIO)`

- [ ] **Step 1: Escrever os testes que falham** em `tests/test_busca_planejada.py`.

Use os fakes `Store` e `Modelos` no molde de `tests/test_compostas.py`:
- `Store` registra as chamadas a `search_norms`, `search_articles` e `search`. Ele devolve `([fonte(f"norma {c}") for c in chaves], ["lc:999"])` em `search_norms`, para provar que a ausente do plano some, e `fonte` com `score` configurável em `search_articles`.
- `Modelos` conta as chamadas a `plano_busca`, devolve um `PlanoBusca` fixo e guarda as `fontes` e as `ausentes` recebidas em `answer`.

Para o `ready()`, use `monkeypatch` em `app.rag.load_prompt`.

```python
PLANO = PlanoBusca(normas=("lc:87",), artigos=(("lc:87", "12"),), consultas=("fato gerador do ICMS",))

def test_plano_entra_nos_candidatos_sem_virar_citado():
    store, modelos = Store(), Modelos(PLANO)
    RagService(Settings(reranker_url=None, busca_planejada=True), store, modelos).query("Quando o ICMS incide?")
    assert modelos.chamadas_plano == 1
    assert store.normas == [["lc:87"]] and store.artigos == [[("lc:87", "12")]]
    assert sorted(store.consultas) == ["Quando o ICMS incide?", "fato gerador do ICMS"]
    textos = [f.text for f in modelos.fontes]
    assert "norma lc:87" in textos and "fato gerador do ICMS 1" in textos

def test_plano_nao_gera_aviso_de_norma_ausente():
    ...  # mesmo cenário: assert modelos.ausentes == []

def test_plano_nao_roda_com_norma_citada():
    ...  # query("O que diz a LC 87 sobre importação?"): assert modelos.chamadas_plano == 0

def test_flag_desligada_nao_chama_plano_nem_exige_prompt(monkeypatch):
    ...  # Settings(busca_planejada=False): chamadas_plano == 0; ready() não carrega "rag/plano-busca"
    ...  # e com a flag ligada, ready() carrega

def test_artigo_planejado_abaixo_do_limiar_sai():
    ...  # search_articles devolve score 0.3 com score_threshold=0.5: o texto não chega a modelos.fontes

def test_segunda_busca_reaproveita_o_plano():
    ...  # Settings(guardrails_texto=True, retry_recusa=True, busca_planejada=True); answer recusa na 1ª
    ...  # ("Os documentos não tratam disso."): chamadas_plano == 1 e store.normas tem 2 entradas iguais
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `cd backend/api && python -m pytest tests/test_busca_planejada.py -q`
Expected: FAIL (`ImportError` de `PlanoBusca` em `app.rag`, ou contagens erradas).

- [ ] **Step 3: Implementar em `app/rag.py`**

- `buscar_planejados`, nesta ordem:
  - `store.search_norms(vector, list(plano.normas))[0]` (descarta as ausentes);
  - `store.search_articles(vector, list(plano.artigos))`, filtrado por `score >= limiar`;
  - para cada consulta, `store.search(models.embed_question(c), c)`.
  - Plano vazio não chama o store.
- `_plano`: devolve `PLANO_VAZIO` se `not self.settings.busca_planejada` ou se `chaves_normas(question) or artigos_citados(question)`; senão, `self.models.plano_busca(question)`.
- `query`: `plano = self._plano(question)` logo depois de `embed_question`. Passa a `_contexto(question, vector, plano)` e a `_tentar_ampliado(question, vector, sources, answer, plano)`, que o repassa ao `_contexto`.
- `_contexto`: `planejados = buscar_planejados(self.store, self.models, vector, plano, self.settings.score_threshold)`; `candidatos = combinar([], citados + planejados + self.store.search(vector, question), 1000)`. O resto não muda.
- `ready()`: `if self.settings.busca_planejada: load_prompt("rag/plano-busca")`; o bloco de `transport/json-schema` passa a valer também nesse caso.

- [ ] **Step 4: Rodar a suíte do RAG**

Run: `cd backend/api && python -m pytest tests/test_busca_planejada.py tests/test_rag.py tests/test_compostas.py tests/test_busca_hibrida.py tests/test_reranker.py tests/test_trecho_seguinte.py tests/test_buscar_artigo.py -q`
Expected: todos passam (os fakes antigos não têm `plano_busca`; com a flag desligada, ele não é chamado).

- [ ] **Step 5: Commit**

```bash
git add backend/api/app/rag.py backend/api/tests/test_busca_planejada.py
git commit -m "feat(rag): achados do plano entram nos candidatos do reranker"
```

---

### Task 3: camada `plano_rerank` e conjunto de desenvolvimento ampliado

**Files:**
- Modify: `scripts/medir_recuperacao_qdrant.py`

**Interfaces:**
- Consumes: `buscar_planejados` (Task 2), `LocalModels.plano_busca` e `PLANO_VAZIO` (Task 1).
- Produces: a CLI `--gt` repetível (`action="append"`; sem nenhum, usa `ground_truth_avaliacao.jsonl`) e `--plano` (liga a camada `plano_rerank`). A saída JSON ganha `"fora_do_mapa": [ids]` e `"planos": {id: {"normas", "artigos", "consultas"}}`.

- [ ] **Step 1: Estender `_verificar()`** com um caso de `carregar_casos` usando um arquivo temporário (`tempfile`). Uma pergunta tem a fonte fora do mapa e sai, com o id devolvido; outra fica. Hoje o script dá `KeyError` nesse caso.

`carregar_casos(caminho, mapa) -> tuple[list[dict], list[str]]` passa a devolver `(casos, ids_fora_do_mapa)`.

- [ ] **Step 2: Rodar e ver falhar**

Run: `python -c "import sys; sys.argv=['x']; sys.path.insert(0,'scripts'); import medir_recuperacao_qdrant as m; m._verificar()"`
Expected: FAIL (`KeyError` ou `ValueError` ao desempacotar).

- [ ] **Step 3: Implementar**

- `carregar_casos` pula a pergunta com fonte fora do mapa e devolve o id dela.
- `main` lê todos os `--gt`, junta os casos e grava `fora_do_mapa`.
- Com `--plano`:
  - `plano = modelos.plano_busca(q)` se a pergunta não cita norma nem artigo; senão, `PLANO_VAZIO`.
  - `planejados = buscar_planejados(store, modelos, vetor, plano, settings.score_threshold)`.
  - Camada `"plano_rerank": combinar(citados, reranker.reordenar(q, combinar([], citados + planejados + hibridos, 1000)), maior)`.
- Atualizar a docstring: as cinco camadas, o `--gt` repetível e o `--plano`, que exige `LLM_PROVIDER=deepseek`, `DEEPSEEK_API_KEY` e as chaves do Langfuse no ambiente.

- [ ] **Step 4: Rodar o self-check e a medição sem plano**

Run: `python -c "import sys; sys.argv=['x']; sys.path.insert(0,'scripts'); import medir_recuperacao_qdrant as m; m._verificar(); print('ok')"`
Expected: `ok`.

Com os serviços de pé (qdrant, embeddings, reranker) e o ambiente da medição de 05/12 (`COLLECTION_NAME=knowledge_base_v2`, URLs em `127.0.0.1`), rode sem `--plano` nos 6 conjuntos de desenvolvimento:
- `ground_truth_avaliacao`
- `teste_final_2026-11-07`
- `teste_final_v2_2026-11-07`
- `teste_final_v3_2026-11-07`
- `teste_compostas_2026-11-07`
- `teste_compostas_confirmacao_2026-11-07`

Grave em `data/benchmark/recuperacao_dev_ampliado_base.json`.
Expected: `perguntas: 97` e `fora_do_mapa: []`, conferidos em 05/12.

- [ ] **Step 5: Commit**

```bash
git add scripts/medir_recuperacao_qdrant.py data/benchmark/recuperacao_dev_ampliado_base.json
git commit -m "feat(avaliacao): camada plano_rerank e vários conjuntos na medição de recuperação"
```

---

### Task 4: publicar `rag/plano-busca` no Langfuse — **BLOQUEADA até o ok do Lucas**

- [ ] **Step 1:** pedir ao Lucas o ok para criar o prompt `rag/plano-busca` com o label `production` no projeto compartilhado do Langfuse. Não seguir sem resposta explícita.
- [ ] **Step 2:** com o ok, rodar `python scripts/import_langfuse_prompts.py`, com as chaves do Langfuse de `backend/.env.prod` lidas por `dotenv_values` e sem imprimir os valores. O script só cria o que falta e não sobrescreve os prompts que já existem.
Expected: a saída lista `rag/plano-busca v1`, e os outros prompts aparecem com as versões atuais.

---

### Task 5: medição no desenvolvimento (3 rodadas)

Depende da Task 4.

- [ ] **Step 1:** rodar 3 vezes `--plano` nos mesmos 6 conjuntos da Task 3, com `LLM_PROVIDER=deepseek` e `GENERATION_MODEL=deepseek-chat`. Gravar em `data/benchmark/recuperacao_dev_ampliado_plano_{1,2,3}.json`.
- [ ] **Step 2:** tabela com Recall@8 e MRR@8, estrita e leniente:
  - colunas: `rerank_norma` e `plano_rerank` por rodada;
  - amplitude = melhor menos pior das 3 rodadas de `plano_rerank`;
  - quantas perguntas tiveram plano;
  - concordância das normas do plano entre as rodadas.
- [ ] **Step 3: decisão.** Só segue para a Task 6 se o ganho mínimo de `plano_rerank` sobre `rerank_norma` em Recall@8 leniente for maior que a amplitude e o MRR@8 cair no máximo 0,01. Se não passar, parar e relatar ao Lucas, com a tabela e as perguntas que pioraram.
- [ ] **Step 4:** commitar os 3 JSON e a tabela em `data/benchmark/recuperacao_dev_ampliado_plano.md`.

---

### Task 6: experimento final e PR

Depende da Task 5 aprovada.

- [ ] **Step 1:** em `data/benchmark/experimentos-2026-12-04-deepseek.json`, criar `deepseek_busca_planejada` como cópia do `env` de `deepseek_leis_base_indice`, mais `"BUSCA_PLANEJADA": "true"`. O `RETRY_RECUSA` fica como está no baseline, para mudar uma variável só.
- [ ] **Step 2:** rodar com `scripts/experimentos.py --so deepseek_busca_planejada --data 2026-12-04`, como nas medições de 05/12.
Expected: `data/benchmark/experimentos-2026-12-04/deepseek_busca_planejada/{resultado,recuperacao}.json` e `comparacao.md` atualizado.
- [ ] **Step 3:** comparar com `deepseek_leis_base_indice`:
  - Recall@8 e MRR@8 (estrita e leniente);
  - `artigo_esperado` e `citacao_suportada`;
  - recusas por status **e pela leitura do texto**;
  - latência mediana e p95 (metas de 5 s e 15 s).
- [ ] **Step 4:** commit dos resultados. Push de `feat/busca-planejada` e PR com base `feat/recuperacao-leis-base`. A descrição traz a tabela, o critério da spec e a recomendação (ligar por padrão ou não). A flag segue `false`; mudar o padrão é decisão do Lucas.
