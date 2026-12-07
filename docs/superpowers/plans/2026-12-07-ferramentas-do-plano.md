# Ferramentas do plano Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** os trechos certos das normas que o plano deduz chegam ao reranker: mais trechos por norma, sem o corte de `SCORE_THRESHOLD`, e consultas do plano buscando só dentro dessas normas.

**Architecture:** um método novo no `VectorStore` (busca densa filtrada por uma ou mais normas, sem limiar) e `buscar_planejados` reescrita em cima dele, devolvendo uma lista só (tudo recebe o reforço). O caminho das normas citadas na pergunta não muda.

**Tech Stack:** Python 3.11, FastAPI, qdrant-client, pytest.

**Spec:** `docs/superpowers/specs/2026-12-07-ferramentas-do-plano-design.md`

## Global Constraints

- Só o caminho do plano muda; `search_norms` e `search_articles` continuam com o comportamento atual para normas e artigos citados na pergunta.
- `plano_trechos_por_norma: int = Field(default=6, ge=1, le=20)` em `Settings`.
- Busca densa (não híbrida) dentro das normas, sem `score_threshold`.
- Plano sem normas: as consultas do plano não rodam.
- Achados do plano continuam depois da busca da pergunta nos candidatos; todos entram em `reforcados`.
- `BUSCA_PLANEJADA` segue `false` por padrão; `RERANK_PLANO_BOOST` segue 0,2.
- Testes da API rodam com `backend/api/.venv/Scripts/python.exe -m pytest` em `backend/api`.

## Review Focus

- Plano com normas que não existem na base: nenhuma busca deve falhar; a lista volta vazia para essas normas, sem aviso de norma ausente.
- Plano só com consultas (sem normas): nenhuma busca na base inteira.
- Plano com o mesmo trecho vindo da norma e do artigo: `combinar` tira o repetido; o id entra uma vez em `reforcados`.
- Pergunta que cita norma: plano não roda (já coberto por `test_plano_nao_roda_com_norma_citada`).
- `--plano` do script de medição usa a mesma `buscar_planejados` que a API.

---

### Task 1: busca dentro das normas no `VectorStore` e ajuste em `Settings`

**Files:**
- Modify: `backend/api/app/vector_store.py` (perto de `search_norms`)
- Modify: `backend/api/app/config.py` (ao lado de `rerank_plano_boost`)
- Test: `backend/api/tests/test_busca_hibrida.py`, `backend/api/tests/test_config.py`

**Interfaces:**
- Produces: `VectorStore.search_in_norms(self, vector: list[float], normas: list[str], limite: int) -> list[Source]` — densa com filtro `norma` em qualquer das `normas` (`MatchAny`), `limite` trechos, sem limiar; `normas` vazia devolve `[]` sem consultar o Qdrant.
- Produces: `Settings.plano_trechos_por_norma` (int, padrão 6, 1 a 20).

- [ ] **Step 1: testes que falham**

```python
def test_busca_dentro_das_normas_sem_limiar(client):
    store = VectorStore(Settings(score_threshold=0.9), client)
    store.ensure_collection()
    longe = [0.0, 1.0] + [0.0] * 1022  # cosseno 0 com eixo(0): abaixo de qualquer limiar
    client.upsert("knowledge_base", [
        ponto(1, eixo(0), "outra", norma=["lc:123"]),
        ponto(2, longe, "lei a", norma=["lc:116"]),
        ponto(3, longe, "lei b", norma=["lc:116"]),
        ponto(4, longe, "lei c", norma=["ec:132"]),
    ])
    assert {s.id for s in store.search_in_norms(eixo(0), ["lc:116"], 6)} == {2, 3}
    assert {s.id for s in store.search_in_norms(eixo(0), ["lc:116", "ec:132"], 6)} == {2, 3, 4}
    assert len(store.search_in_norms(eixo(0), ["lc:116", "ec:132"], 2)) == 2
    assert store.search_in_norms(eixo(0), [], 6) == []
    assert store.search_in_norms(eixo(0), ["lei:9999"], 6) == []
```

Em `test_config.py`, no teste `test_busca_planejada_desligada_por_padrao`: `assert Settings().plano_trechos_por_norma == 6`.

- [ ] **Step 2:** rodar `-k "dentro_das_normas or busca_planejada_desligada"`. Expected: FAIL (`AttributeError` / campo ausente).
- [ ] **Step 3:** implementar o método e o campo (comentário de uma linha no campo, como os vizinhos).
- [ ] **Step 4:** mesmos testes. Expected: PASS.
- [ ] **Step 5:** commit `feat(rag): busca densa dentro das normas, sem limiar, para o plano`.

### Task 2: `buscar_planejados` usa as ferramentas novas

**Files:**
- Modify: `backend/api/app/rag.py` (`buscar_planejados` e `_contexto`)
- Modify: `scripts/medir_recuperacao_qdrant.py` (chamada de `buscar_planejados`)
- Test: `backend/api/tests/test_busca_planejada.py`

**Interfaces:**
- Consumes: `VectorStore.search_in_norms`, `Settings.plano_trechos_por_norma` (Task 1); `VectorStore.search_articles` (atual).
- Produces: `buscar_planejados(store, models, vector: list[float], plano: PlanoBusca, por_norma: int) -> list[Source]`:
  - plano vazio → `[]`;
  - para cada norma do plano: `search_in_norms(vector, [norma], por_norma)`;
  - `search_articles(vector, list(plano.artigos))` sem filtro de score;
  - se o plano tem normas, para cada consulta: `search_in_norms(models.embed_question(consulta), list(plano.normas), por_norma)`.
- `_contexto`: `planejados = buscar_planejados(...)`; candidatos `citados + self.store.search(vector, question) + planejados`; `reforcados = {f.id for f in planejados}`.
- Script: mesma troca; `candidatos = combinar([], citados + hibridos + planejados, 1000)` e `reforcados = {f.id for f in planejados}`.

- [ ] **Step 1: testes** — no fake `Store` de `test_busca_planejada.py`, acrescentar `search_in_norms(self, vetor, normas, limite)` que registra `(tuple(normas), limite)` em `self.dentro` e devolve `[fonte(f"{n} {i}", 0.1) for n in normas for i in range(min(limite, 2))]` (nota 0,1: abaixo do limiar). Ajustar/escrever:
  - `test_plano_entra_nos_candidatos_sem_virar_citado`: `store.consultas == ["Quando o ICMS incide?"]` (consulta do plano não vai à base inteira); `store.dentro` contém `(("lc:87",), 6)` duas vezes (norma e consulta); textos das fontes contêm `"lc:87 0"`.
  - `test_trechos_do_plano_entram_mesmo_abaixo_do_limiar` (substitui `test_artigo_planejado_abaixo_do_limiar_sai`): com `Store(score_artigo=0.3)` e `score_threshold=0.5`, `"artigo lc:87 12"` e `"lc:87 0"` estão nas fontes.
  - `test_consultas_do_plano_nao_rodam_sem_normas`: plano `PlanoBusca(consultas=("fato gerador",))` → `store.dentro == []` e `store.consultas == ["Quando o ICMS incide?"]`.
  - `test_reforco_vai_para_todos_os_achados_do_plano` (substitui o atual): `reforcados == {"lc:87 0", "lc:87 1", "artigo lc:87 12"}`.
  - `test_plano_trechos_por_norma_vem_das_settings`: com `plano_trechos_por_norma=3`, `(("lc:87",), 3)` em `store.dentro`.
  - `test_segunda_busca_reaproveita_o_plano`: trocar a asserção de `store.normas` pela contagem de chamadas em `store.dentro` (2 por busca, 4 no total).
- [ ] **Step 2:** `pytest tests/test_busca_planejada.py`. Expected: os testes novos/alterados FAIL.
- [ ] **Step 3:** reescrever `buscar_planejados` e os dois chamadores; docstring diz que nada do plano passa pelo limiar e por quê (o reranker decide; o corte tirava LC 116, EC 132 e Lei 9.249 inteiras).
- [ ] **Step 4:** `pytest tests/test_busca_planejada.py` e a suíte da API. Expected: PASS; só as 10 falhas antigas de `test_battery_runner`. `python scripts/medir_recuperacao_qdrant.py --help` sem erro.
- [ ] **Step 5:** commit `feat(rag): plano busca dentro das normas deduzidas, sem limiar`.

### Task 3: medição no desenvolvimento ampliado

- [ ] **Step 1:** 3 rodadas com o runner `recup_ampliado.py` (env do experimento `deepseek_busca_planejada`, que já traz `RERANK_PLANO_BOOST=0.2`), saída `data/benchmark/recuperacao_dev_ampliado_ferramentas_{1,2,3}.json`, `--plano`.
Expected: camada `plano_rerank` nas 3.
- [ ] **Step 2:** comparar `plano_rerank` (novo) com `plano_rerank_0.2` de `recuperacao_dev_ampliado_reforco_{1,2,3}.json`: Recall@8 e MRR@8 estrita/leniente, Recall@20, ganho mínimo × amplitude.
- [ ] **Step 3:** relatório `data/benchmark/recuperacao_dev_ampliado_ferramentas.md` e commit dos 4 arquivos. Se o critério falhar, parar e levar ao Lucas antes da Task 4.

### Task 4: experimento final e PR

- [ ] **Step 1:** `deepseek_ferramentas_plano` em `data/benchmark/experimentos-2026-12-04-deepseek.json`: cópia do env de `deepseek_busca_planejada` mais `"PLANO_TRECHOS_POR_NORMA": "6"`; nota em `_nota`.
- [ ] **Step 2:** rodar com o runner `medir.py --so deepseek_ferramentas_plano --data 2026-12-04`.
- [ ] **Step 3:** comparar com `deepseek_busca_planejada`: Recall/MRR, `artigo_esperado`, `citacao_suportada`, recusas por status e pela leitura, latência mediana e p95 (perguntas com e sem plano).
- [ ] **Step 4:** commit dos resultados; push de `feat/ferramentas-do-plano`; PR com base `feat/busca-planejada`, tabela e recomendação.
