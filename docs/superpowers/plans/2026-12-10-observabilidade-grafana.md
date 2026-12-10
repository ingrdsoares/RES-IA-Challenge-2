# Observabilidade com Grafana: plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Expor métricas, prontidão detalhada e tempos do processamento do Sócio Digital para um
Grafana provisionado por arquivo, com alertas por e-mail, sem expor nada à internet e sem dado
pessoal.

**Architecture:** A API e o dispatcher servem `/metrics` (Prometheus) em portas só da rede do
Docker (9100 e 9101). O worker não expõe porta: o processamento é medido pelo banco (horários
novos em `operations`/`agent_steps`) e lido pelo coletor do dispatcher e por views do Postgres. Um
overlay do compose sobe Prometheus, Grafana, exportadores e um passo de inicialização; painéis e
alertas ficam versionados em `backend/observabilidade/`.

**Tech Stack:** FastAPI, `prometheus-client`, SQLAlchemy/Alembic (Postgres 16), RQ/Redis, Docker
Compose, Prometheus, Grafana (provisionamento por arquivo e Grafana Alerting), `postgres_exporter`,
`redis_exporter`.

**Spec:** [`docs/superpowers/specs/2026-12-10-observabilidade-grafana-design.md`](../specs/2026-12-10-observabilidade-grafana-design.md)

## Global Constraints

- Nenhum rótulo de métrica nem coluna de view com `account_id`, `owner_id`, `company_id`,
  `conversation_id`, `request_id`, e-mail, conteúdo ou JSON de `payload`/`result`/`context`.
- Rótulo `route` é o **modelo** da rota (`/operacoes/{operation_id}`); caminho sem rota casada vira
  `route="unmatched"`.
- Prefixo `sd_` em toda métrica própria; rótulos fechados exatamente como no catálogo da spec.
- `/metrics` da API na porta **9100**, do dispatcher na **9101**, sem `ports:` no compose.
- Falha de instrumentação nunca derruba nem atrasa uma requisição ou o laço do dispatcher (captura
  e `logger.warning`).
- `/ready`: obrigatórias `postgres`, `redis`, `qdrant`, `embeddings`, `langfuse` → 200
  `"ready"` / 503 `"unavailable"`; informativas `llm`, `reranker` → 200 `"degraded"`. Valores de
  check: `"ok"`, `"fail"`, `"disabled"`.
- Verificação do LLM nunca gera texto: `GET {base_url}/models` na nuvem, cache de 60 s.
- Grafana só em `127.0.0.1:3001` na VM; acesso por túnel SSH.
- Overlay ligado no deploy por `OBSERVABILIDADE=true` em `backend/.env.prod`.
- Limites de memória: Prometheus 512 MB, Grafana 256 MB, cada exportador 64 MB; retenção 15 dias.
- Mensagens de log e textos em português, no tom do restante do código.

## Review Focus

1. **Varredura de URLs inexistentes** (`/wp-admin`, `/api/x/<uuid>` de bots) → nenhuma série nova
   por caminho; tudo cai em `route="unmatched"`. Teste na Task 1.
2. **Porta de métricas ocupada** (dois `create_app` no mesmo processo, `--reload`) → a API sobe
   normalmente e só registra aviso. Teste na Task 1.
3. **Chave do provedor de LLM inválida (401)** → `llm: "fail"`, HTTP 200 `"degraded"`, sem a chave
   nem a mensagem do provedor no corpo ou no log. Teste na Task 3.
4. **Redis fora do ar na hora da coleta do dispatcher** → as métricas vindas do banco continuam
   saindo, as do Redis somem, nada lança exceção. Teste na Task 5.
5. **Operações anteriores à migração (horários nulos) e pausadas em `awaiting_data`** → views
   retornam duração nula sem erro; `sd_operation_oldest_queued_seconds` ignora quem passou por
   esclarecimento. Testes nas Tasks 4 e 5.

---

## Estrutura de arquivos

| Arquivo | Responsabilidade |
| --- | --- |
| `backend/api/app/observabilidade/__init__.py` | Pacote. |
| `backend/api/app/observabilidade/metricas.py` | Definição de todas as métricas da API, middleware HTTP, servidor da porta 9100. |
| `backend/api/app/observabilidade/prontidao.py` | Verificações por dependência do `/ready`, cache do LLM, laço periódico que atualiza `sd_dependency_up`. |
| `backend/api/app/observabilidade/coletor_fila.py` | Coletor do dispatcher (banco + Redis) e servidor da porta 9101. |
| `backend/api/app/observabilidade/views.py` | SQL das views do esquema `observabilidade` (usado pela migração e pelos testes). |
| `backend/api/app/observabilidade/logs.py` | Formatter JSON sobre o `LGPDSanitizingFormatter` e `request_id` por contextvar. |
| `backend/api/app/jobs/healthcheck.py` | Healthcheck do contêiner do worker pelo heartbeat do RQ. |
| `backend/api/migrations/versions/0019_observabilidade.py` | Horários novos e views. |
| `backend/observabilidade/` | `prometheus.yml`, `init/grafana_reader.sh`, `grafana/provisioning/{datasources,dashboards,alerting}/`, `grafana/dashboards/*.json`. |
| `backend/compose.observability.yaml` | Overlay da stack de observabilidade. |

---

### Task 1: Métricas HTTP da API na porta 9100

**Files:**
- Create: `backend/api/app/observabilidade/__init__.py`, `backend/api/app/observabilidade/metricas.py`
- Modify: `backend/api/app/main.py` (lifespan e middleware), `backend/api/app/config.py`,
  `backend/api/requirements.txt`, `backend/api/tests/conftest.py`
- Test: `backend/api/tests/test_observabilidade_metricas.py`

**Interfaces:**
- Produces (em `app.observabilidade.metricas`):
  - Objetos de métrica no registro padrão do `prometheus_client`: `HTTP_REQUESTS` (`sd_http_requests_total`, rótulos `method, route, status_class`), `HTTP_DURATION` (`sd_http_request_duration_seconds`, `method, route`), `HTTP_IN_PROGRESS` (`sd_http_requests_in_progress`), `DEPENDENCY_UP` (`sd_dependency_up`, `dependency`), `DEPENDENCY_ERRORS` (`sd_dependency_errors_total`, `dependency, kind`), `RATE_LIMITED` (`sd_rate_limited_total`, `namespace`), `AI_QUOTA_REJECTIONS` (`sd_ai_quota_rejections_total`, `scope`), `RAG_QUERIES` (`sd_rag_queries_total`, `status`), `RAG_DURATION` (`sd_rag_query_duration_seconds`, `status`), `BUILD_INFO` (`sd_build_info`, `version, commit, environment`).
  - `def route_label(request: Request) -> str` — `request.scope["route"].path` ou `"unmatched"`.
  - `async def metrics_middleware(request: Request, call_next) -> Response`
  - `def start_metrics_server(port: int) -> bool` — `True` se subiu, `False` (com aviso) se a porta estiver ocupada.
  - `def safe(fn: Callable[[], None]) -> None` — executa `fn` e engole qualquer exceção com `logger.warning`; usado por todas as tasks para incrementar métricas.
- Settings novos: `metrics_enabled: bool = True`, `metrics_port: int = 9100`, `dispatcher_metrics_port: int = 9101`.

- [ ] **Step 1: Escrever os testes que falham**

Os testes leem `prometheus_client.REGISTRY` com `REGISTRY.get_sample_value(...)`, comparando antes/depois (o registro é global).

```python
def test_rota_com_parametro_usa_o_modelo(client_com_metricas):
    client_com_metricas.get(f"/operacoes/{uuid4()}")  # 401/404, tanto faz
    texto = generate_latest(REGISTRY).decode()
    assert 'route="/operacoes/{operation_id}"' in texto
    assert not re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-", texto)

def test_caminho_inexistente_vira_unmatched(client_com_metricas):
    antes = valor("sd_http_requests_total", method="GET", route="unmatched", status_class="4xx")
    client_com_metricas.get("/wp-admin/setup.php")
    assert valor(...mesmos rótulos...) == antes + 1

def test_5xx_conta_na_classe_certa(client_com_metricas):  # rota de teste que lança RuntimeError
    ...  # sd_http_requests_total{status_class="5xx"} +1 e histograma com count +1

def test_falha_da_metrica_nao_derruba_a_requisicao(client_com_metricas, monkeypatch):
    monkeypatch.setattr(metricas.HTTP_REQUESTS, "labels", explode)
    assert client_com_metricas.get("/health").status_code == 200

def test_porta_ocupada_nao_impede_a_api(caplog):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0)); s.listen()
        assert metricas.start_metrics_server(s.getsockname()[1]) is False
    assert "porta" in caplog.text.lower()

def test_build_info_tem_versao_e_ambiente(client_com_metricas):
    assert valor("sd_build_info", version=ANY_STR, ...) == 1  # verificar via texto
```

`client_com_metricas`: `TestClient(create_app(service=service))` com `METRICS_ENABLED=false` (não abre porta) — o middleware fica ativo de qualquer jeito; só o servidor da porta depende da flag.

- [ ] **Step 2: Rodar e ver falhar**

Run: `cd backend/api && pytest tests/test_observabilidade_metricas.py -v`
Expected: FAIL (`ModuleNotFoundError: app.observabilidade`)

- [ ] **Step 3: Implementar**

- `requirements.txt`: `prometheus-client>=0.21,<1`.
- `metricas.py` conforme Interfaces. Buckets dos histogramas: `(0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60, 120)`. `status_class = f"{status // 100}xx"`; exceção não tratada conta como `5xx` e é relançada.
- `main.py`: registrar `metrics_middleware` com `@app.middleware("http")` **antes** do de segurança (para medir o tempo total); no lifespan, `if config.metrics_enabled: start_metrics_server(config.metrics_port)`; definir `BUILD_INFO.labels(version=APP_VERSION, commit=GIT_COMMIT_SHA, environment=ENVIRONMENT).set(1)` com os mesmos `os.getenv` do `/version`.
- `tests/conftest.py`: fixture autouse `monkeypatch.setenv("METRICS_ENABLED", "false")` para todos os testes.

- [ ] **Step 4: Rodar e ver passar**

Run: `cd backend/api && pytest tests/test_observabilidade_metricas.py tests/test_api.py tests/test_security_headers.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add backend/api/app/observabilidade backend/api/app/main.py backend/api/app/config.py backend/api/requirements.txt backend/api/tests/conftest.py backend/api/tests/test_observabilidade_metricas.py
git commit -m "feat(observabilidade): métricas HTTP da API na porta interna 9100"
```

---

### Task 2: Contadores de dependência, rate limit, cota e RAG

**Files:**
- Modify: `backend/api/app/errors.py`, `backend/api/app/llm_client.py`, `backend/api/app/models.py`,
  `backend/api/app/vector_store.py`, `backend/api/app/main.py` (handler de `DependencyUnavailable` e
  `/rag/query`), `backend/api/app/rate_limit.py`
- Test: `backend/api/tests/test_observabilidade_contadores.py`

**Interfaces:**
- Consumes: `DEPENDENCY_ERRORS`, `RATE_LIMITED`, `AI_QUOTA_REJECTIONS`, `RAG_QUERIES`, `RAG_DURATION`, `safe` (Task 1).
- Produces:
  - `dependency_errors(service: str, dependency: str)` — novo parâmetro obrigatório; a exceção lançada recebe o atributo `dependency`. Valores: `llm_client` → `"llm"`, `models.py` Ollama → `"ollama"`, embeddings → `"embeddings"`, `vector_store` → `"qdrant"`.
  - `def error_kind(exc: DependencyUnavailable) -> str` em `metricas.py`: `DependencyTimeout`→`"timeout"`, `CollectionIncompatible`→`"incompatible"`, `QueryBusy`→`"busy"`, `PromptUnavailable`→`"prompt"`, demais→`"unavailable"`. Dependência de `PromptUnavailable` é `"langfuse"`; sem atributo, `"unknown"`.

- [ ] **Step 1: Escrever os testes que falham**

```python
def test_timeout_do_qdrant_conta_dependencia_e_tipo(service, monkeypatch): ...
    # store.search lança DependencyTimeout com dependency="qdrant"; POST /rag/query → 504
    # sd_dependency_errors_total{dependency="qdrant",kind="timeout"} +1

def test_dependency_errors_marca_a_dependencia():
    with pytest.raises(DependencyUnavailable) as e:
        with dependency_errors("Qdrant", "qdrant"):
            raise httpx.ConnectError("x")
    assert e.value.dependency == "qdrant"

def test_rag_query_conta_por_status(service):  # base vazia → status "empty_knowledge_base"
    # sd_rag_queries_total{status="empty_knowledge_base"} +1 e sd_rag_query_duration_seconds_count +1

def test_429_conta_por_namespace():  # RateLimiter(requests_limit=1) com Redis falso (objeto com eval)
    # segunda chamada → 429 e sd_rate_limited_total{namespace="general"} +1

def test_cota_esgotada_conta_escopo():  # redis falso cujo eval devolve 2
    # sd_ai_quota_rejections_total{scope="global"} +1
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `cd backend/api && pytest tests/test_observabilidade_contadores.py -v`
Expected: FAIL (`TypeError` em `dependency_errors` / contadores sem incremento)

- [ ] **Step 3: Implementar**

Incrementos sempre via `safe(...)`. No `/rag/query`, medir no `finally` já existente (mesmo `status` e latência usados em `registrar`). Em `rate_limit.py`, incrementar onde hoje há `logger.warning` de limite e de cota (`estourou == 1` → `"account"`, `2` → `"global"`).

- [ ] **Step 4: Rodar e ver passar**

Run: `cd backend/api && pytest tests/test_observabilidade_contadores.py tests/test_api.py tests/test_llm_client.py tests/test_vector_store.py tests/test_models.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git commit -am "feat(observabilidade): contadores de dependência, rate limit, cota e RAG"
```

---

### Task 3: `/ready` detalhado e `sd_dependency_up`

**Files:**
- Create: `backend/api/app/observabilidade/prontidao.py`
- Modify: `backend/api/app/rag.py` (extrair `check_prompts`), `backend/api/app/main.py` (rota `/ready`, lifespan)
- Test: `backend/api/tests/test_observabilidade_prontidao.py`, ajustar `backend/api/tests/test_api.py`

**Interfaces:**
- Consumes: `DEPENDENCY_UP` (Task 1).
- Produces:
  - `RagService.check_prompts() -> None` — os `load_prompt` hoje em `ready()`; `ready()` passa a ser `ensure_collection(); models.check_models(); check_prompts()`.
  - `OBRIGATORIAS = ("postgres", "redis", "qdrant", "embeddings", "langfuse")`, `INFORMATIVAS = ("llm", "reranker")`.
  - `def verificar(app: FastAPI) -> dict[str, str]` — roda cada check, atualiza `DEPENDENCY_UP` (1 se `"ok"`, 0 se `"fail"`, sem série se `"disabled"`).
  - `def resumo(checks: dict[str, str]) -> tuple[int, str]` — `(200,"ready")`, `(200,"degraded")` ou `(503,"unavailable")`.
  - `class VerificadorLLM` com `__call__(settings) -> str` e cache de 60 s (relógio injetável para teste).
  - `def iniciar_verificacao_periodica(app: FastAPI, intervalo: float = 30) -> threading.Event` — thread daemon que chama `verificar`; o lifespan a inicia se `metrics_enabled` e a encerra no `finally`.

Checks: `postgres` = `SELECT 1` em `app.state.db_factory`; `redis` = `app.state.redis.ping()`; `qdrant` = `rag.store.ensure_collection()`; `embeddings` = `rag.models.check_models()` (com Ollama, cobre também o modelo de geração, como hoje); `langfuse` = `rag.check_prompts()`; `llm` = Ollama → `"ok"` se `check_models` passou, nuvem → `GET {<provider>_base_url}/models` com `Authorization: Bearer <chave>` e `reranker_timeout`; `reranker` = `"disabled"` sem `RERANKER_URL`, senão `GET {reranker_url}/health`. Cada check com timeout próprio (os clientes já têm); qualquer exceção → `"fail"`, sem mensagem no corpo.

- [ ] **Step 1: Escrever os testes que falham**

```python
def test_tudo_ok_responde_ready(app_ok): assert r.status_code == 200 and r.json() == {"status": "ready", "checks": {..., "reranker": "disabled"}}
def test_redis_fora_responde_503_unavailable(app_ok, monkeypatch): ...  # checks["redis"] == "fail"
def test_llm_401_responde_200_degraded_sem_vazar_chave(app_nuvem):  # MockTransport devolve 401 com corpo "invalid key sk-123"
    assert r.status_code == 200 and r.json()["status"] == "degraded"
    assert "sk-" not in r.text and "sk-" not in caplog.text
def test_verificador_llm_usa_cache_de_60s():  # duas chamadas em t=0 e t=59 → 1 requisição; t=61 → 2
def test_dependency_up_reflete_os_checks(app_ok):  # sd_dependency_up{dependency="qdrant"} == 1; reranker sem série
```

Ajustar `test_readiness_requires_models_even_with_empty_collection`: continua 503 e acrescenta `checks["embeddings"] == "fail"`.

- [ ] **Step 2: Rodar e ver falhar**

Run: `cd backend/api && pytest tests/test_observabilidade_prontidao.py -v`
Expected: FAIL

- [ ] **Step 3: Implementar** conforme Interfaces. A rota `/ready` devolve `JSONResponse(status_code=codigo, content={"status": s, "checks": checks})` diretamente (não usa `HTTPException`, então o tratamento de `legacy_paths` não interfere).

- [ ] **Step 4: Rodar e ver passar**

Run: `cd backend/api && pytest tests/test_observabilidade_prontidao.py tests/test_api.py tests/test_rag.py tests/test_prompt_management.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git commit -am "feat(observabilidade): /ready por dependência e sd_dependency_up"
```

---

### Task 4: Horários de processamento e views do Postgres

**Files:**
- Create: `backend/api/migrations/versions/0019_observabilidade.py`, `backend/api/app/observabilidade/views.py`
- Modify: `backend/api/app/jobs/models.py`, `backend/api/app/assistant/agents/models.py`,
  `backend/api/app/jobs/worker.py` (`execute`), `backend/api/app/assistant/agents/executor.py`
  (`execute_run`), `backend/api/app/assistant/agents/checkpoints.py`
- Test: `backend/api/tests/mvp/test_observabilidade_horarios.py`

**Interfaces:**
- Produces:
  - Colunas `started_at` / `finished_at` (`DateTime(timezone=True)`, nulas) em `Operation` e `AgentStep`.
  - `VIEWS: dict[str, str]` em `views.py` — nome qualificado → `SELECT` da view; `def criar_views(conn) -> None` (executa `CREATE SCHEMA IF NOT EXISTS observabilidade` e `CREATE OR REPLACE VIEW` para cada uma). Colunas exatamente as da tabela de E6 na spec; tokens de `etapas_agente` como `(usage->>'input_tokens')::int AS tokens_entrada` e `(usage->>'output_tokens')::int AS tokens_saida` (confirmar as chaves gravadas em `usage` pelo `llm_client` e usar as mesmas). `observabilidade.operacoes` ganha ainda `com_esclarecimento boolean` = `EXISTS` em `agent_runs` da operação com `confirmations > 0` (sem expor o id), usada pelo painel de tempo.
  - Migração `0019_observabilidade` (`down_revision = "0018_reminders"`): adiciona as 4 colunas e chama `criar_views`; o downgrade faz `DROP SCHEMA observabilidade CASCADE` e remove as colunas.

Regras de preenchimento (spec, E5):
- `worker.execute`: ao ir para `running`, `started_at = started_at or agora`; ao virar `succeeded` ou `failed`, `finished_at = agora`.
- `executor.execute_run`: no primeiro bloco com lock, se a operação seguir adiante, `started_at = started_at or agora`; nas atribuições de `op.status` terminais (`succeeded`, `failed`), `finished_at = agora`. O ponto de `awaiting_data` não grava `finished_at`.
- `checkpoints`: `start_step` → `step.started_at = step.started_at or agora`; `finish_step` → `finished_at = agora`; `fail_step` não transitório → `finished_at = agora`.

- [ ] **Step 1: Escrever os testes que falham** (Postgres de teste, padrão de `tests/mvp`)

```python
def test_execute_grava_inicio_uma_vez_e_fim_no_estado_final(factory):  # handler falha 1x (volta a queued) e depois passa
    assert op.started_at == primeiro_inicio and op.finished_at is not None
def test_awaiting_data_nao_grava_fim(...)  # reaproveitar o cenário de test_agent_runs que pausa
def test_etapa_grava_inicio_na_primeira_tentativa_e_fim_ao_concluir(...)
def test_views_nao_tem_colunas_identificadoras(factory):
    criar_views(conn)
    cols = colunas de information_schema.columns where table_schema='observabilidade'
    assert not cols & {"account_id","owner_id","company_id","conversation_id","request_id","payload","result","context","usage"}
def test_views_aceitam_linhas_antigas_com_horario_nulo(factory):  # operação sem started_at → SELECT na view retorna a linha sem erro
```

- [ ] **Step 2: Rodar e ver falhar**

Run (serviços de teste no ar, ver "Os testes de acesso" em `backend/README.md`): `cd backend/api && pytest tests/mvp/test_observabilidade_horarios.py -v`
Expected: FAIL

- [ ] **Step 3: Implementar** conforme Interfaces.

- [ ] **Step 4: Rodar e ver passar, incluindo a migração**

Run: `cd backend/api && pytest tests/mvp/test_observabilidade_horarios.py tests/mvp/test_jobs.py tests/mvp/test_agent_runs.py tests/mvp/test_agent_checkpoints.py -v`
Expected: PASS
Run: `DATABASE_URL=<postgres de teste> alembic upgrade head && alembic downgrade -1 && alembic upgrade head`
Expected: sem erro

- [ ] **Step 5: Commit**

```bash
git commit -am "feat(observabilidade): horários de processamento e views sem dado pessoal"
```

---

### Task 5: Coletor do dispatcher na porta 9101

**Files:**
- Create: `backend/api/app/observabilidade/coletor_fila.py`
- Modify: `backend/api/app/jobs/outbox.py` (`main`)
- Test: `backend/api/tests/mvp/test_observabilidade_fila.py`

**Interfaces:**
- Consumes: colunas e regras da Task 4; `safe` (Task 1).
- Produces:
  - `class ColetorFila(prometheus_client.registry.Collector)` com `__init__(self, factory, redis: Redis, settings: Settings)` e `collect()`, que gera: `sd_queue_depth{queue="sd"}`, `sd_rq_workers`, `sd_rq_failed_jobs`, `sd_operations{kind,status}`, `sd_operation_oldest_queued_seconds{kind}`, `sd_ai_quota_global_used`, `sd_agent_step_errors_recent{name}`.
  - `ULTIMO_CICLO` = `Gauge("sd_dispatcher_last_cycle_timestamp_seconds")`, atualizado ao fim de cada volta do laço de `outbox.main` (`set_to_current_time()`).
  - `def iniciar(factory, redis, settings) -> None` — registra o coletor num `CollectorRegistry` próprio (com o `ULTIMO_CICLO` e os coletores padrão de processo) e chama `start_http_server(settings.dispatcher_metrics_port, registry=...)`.

Definições:
- `sd_operation_oldest_queued_seconds{kind}` = `now − min(created_at)` entre operações `queued` cujo run não tem `confirmations > 0` (operações sem run entram); sem nenhuma, valor 0.
- `sd_ai_quota_global_used` = valor da chave `cota_ia:{dia}:global` com `dia` = data de hoje em `America/Sao_Paulo` (mesma regra de `rate_limit.debitar_cota_ia`); ausente → 0.
- `sd_agent_step_errors_recent{name}` = etapas com `error IS NOT NULL` e `COALESCE(finished_at, started_at) > now − 15 min`. *(Refinamento da spec: os erros de LLM do assistente acontecem no worker, que não expõe contador; este gauge é o sinal deles para o alerta "LLM falhando".)*
- `sd_rq_workers` = `len(rq.Worker.all(connection=redis))`; `sd_rq_failed_jobs` = `len(FailedJobRegistry("sd", connection=redis))`.
- Parte do banco e parte do Redis em blocos `try` separados: falha de um não impede o outro.

- [ ] **Step 1: Escrever os testes que falham**

```python
def test_conta_operacoes_por_tipo_e_estado(factory, redis): ...
def test_mais_antiga_ignora_quem_passou_por_esclarecimento(factory, redis):
    # op A queued há 20 min com run confirmations=1; op B queued há 2 min sem run → ~120 s
def test_cota_global_le_a_chave_do_dia_em_brasilia(factory, redis): redis.set(f"cota_ia:{hoje_sp}:global", 37) → 37
def test_redis_fora_mantem_metricas_do_banco(factory):  # Redis.from_url("redis://127.0.0.1:1")
    nomes = {m.name for m in ColetorFila(factory, redis_morto, settings).collect()}
    assert "sd_operations" in nomes and "sd_rq_workers" not in nomes
def test_erros_recentes_de_etapa(factory, redis): ...
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `cd backend/api && pytest tests/mvp/test_observabilidade_fila.py -v`
Expected: FAIL

- [ ] **Step 3: Implementar** conforme Interfaces; `outbox.main` chama `iniciar(...)` antes do laço.

- [ ] **Step 4: Rodar e ver passar**

Run: `cd backend/api && pytest tests/mvp/test_observabilidade_fila.py tests/mvp/test_jobs.py -v`
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git commit -am "feat(observabilidade): métricas da fila e do dispatcher na porta interna 9101"
```

---

### Task 6: Healthcheck do worker e logs JSON

**Files:**
- Create: `backend/api/app/jobs/healthcheck.py`, `backend/api/app/observabilidade/logs.py`
- Modify: `backend/api/app/main.py` (middleware grava o `request_id` no contextvar; lifespan chama `configurar_logs("api")`), `backend/api/app/jobs/worker.py` (`main` → `configurar_logs("worker")`), `backend/api/app/jobs/outbox.py` (`main` → `configurar_logs("dispatcher")`), `backend/compose.yaml` e `backend/compose.prod.yaml` (healthcheck do worker)
- Test: `backend/api/tests/test_observabilidade_logs.py`, `backend/api/tests/mvp/test_worker_healthcheck.py`

**Interfaces:**
- Produces:
  - `REQUEST_ID: ContextVar[str | None]` e `def configurar_logs(servico: str, nivel: str = "INFO") -> None` em `logs.py` — handler de stdout com `JsonFormatter(LGPDSanitizingFormatter)`, que emite uma linha JSON com `ts`, `nivel`, `servico`, `logger`, `mensagem` (já sanitizada), `request_id` (se houver) e `excecao` (traceback sanitizado, se houver).
  - `def worker_vivo(redis: Redis, hostname: str, max_idade: int = 60) -> bool` e `main()` em `healthcheck.py` — sai com 0 se algum worker RQ com `hostname` igual ao do contêiner tem `last_heartbeat` com menos de `max_idade` segundos; senão 1.
  - Healthcheck do worker no compose: `["CMD", "python", "-m", "app.jobs.healthcheck"]`, `interval: 30s`, `timeout: 5s`, `retries: 3`, `start_period: 30s`.

- [ ] **Step 1: Escrever os testes que falham**

```python
def test_log_json_tem_request_id_e_redige_cpf(capsys):
    configurar_logs("api"); REQUEST_ID.set("abc")
    logging.getLogger("x").warning("cpf %s", "123.456.789-09")
    linha = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert linha["request_id"] == "abc" and "123.456" not in linha["mensagem"] and linha["servico"] == "api"
def test_worker_vivo_com_heartbeat_recente(redis): ...   # registra Worker(...) e chama register_birth/heartbeat
def test_worker_sem_heartbeat_nao_esta_vivo(redis): assert worker_vivo(redis, "outro-host") is False
```

- [ ] **Step 2: Rodar e ver falhar**

Run: `cd backend/api && pytest tests/test_observabilidade_logs.py tests/mvp/test_worker_healthcheck.py -v`
Expected: FAIL

- [ ] **Step 3: Implementar** conforme Interfaces.

- [ ] **Step 4: Rodar e ver passar**

Run: `cd backend/api && pytest tests/test_observabilidade_logs.py tests/mvp/test_worker_healthcheck.py tests/test_lgpd_sanitizer.py -v`
Expected: PASS
Run: `docker compose -f backend/compose.yaml config -q && docker compose -f backend/compose.prod.yaml --env-file backend/.env.prod.example config -q`
Expected: sem saída (YAML válido); se o `.env.prod.example` não satisfizer as variáveis obrigatórias, exportar valores fictícios no comando.

- [ ] **Step 5: Commit**

```bash
git commit -am "feat(observabilidade): healthcheck do worker e logs JSON com request_id"
```

---

### Task 7: Overlay do compose com Prometheus, exportadores e usuário de leitura

**Files:**
- Create: `backend/compose.observability.yaml`, `backend/observabilidade/prometheus.yml`,
  `backend/observabilidade/init/grafana_reader.sh`
- Modify: `frontend/nginx.conf`, `backend/.env.example`, `backend/.env.prod.example`

**Interfaces:**
- Consumes: portas 9100/9101 (Tasks 1 e 5), esquema `observabilidade` (Task 4).
- Produces: serviços `prometheus`, `postgres-exporter`, `redis-exporter`, `observability-init` e `grafana` (este só com imagem, porta `127.0.0.1:3001:3000`, volume e variáveis; o provisionamento entra na Task 8). Variáveis novas: `GRAFANA_ADMIN_PASSWORD`, `GRAFANA_READER_PASSWORD`, `ALERT_EMAILS`.

Detalhes:
- `prometheus.yml`: `scrape_interval: 15s`; jobs `api` (`api:9100`), `dispatcher` (`dispatcher:9101`), `qdrant` (`qdrant:6333`, `/metrics`), `postgres` (`postgres-exporter:9187`), `redis` (`redis-exporter:9121`). Retenção `--storage.tsdb.retention.time=15d` no `command`.
- `observability-init`: imagem `postgres:16-alpine`, `restart: "no"`, depende de `postgres` saudável e de `migrate` concluído (no prod; no dev, só de `postgres`). Script idempotente: cria o papel `grafana_reader` com `LOGIN` se não existir, sempre `ALTER ROLE ... PASSWORD` com `GRAFANA_READER_PASSWORD`, `GRANT USAGE ON SCHEMA observabilidade` e `GRANT SELECT ON ALL TABLES IN SCHEMA observabilidade`. Nenhum outro privilégio.
- `postgres-exporter` com `DATA_SOURCE_NAME` montado das variáveis já existentes do Postgres.
- Imagens com tag fixa (versão estável atual de cada uma), `mem_limit` conforme Global Constraints, `restart: always`, nenhum `ports:` além do Grafana.
- `nginx.conf`: `location = /api/metrics { return 404; }` antes de `location /api/`.

- [ ] **Step 1: Validar a configuração**

Run: `docker compose -f backend/compose.prod.yaml -f backend/compose.observability.yaml --env-file <env de teste> config -q`
Expected: sem saída
Run: `docker run --rm -v "$PWD/backend/observabilidade:/c" --entrypoint promtool prom/prometheus:<tag> check config /c/prometheus.yml`
Expected: `SUCCESS`

- [ ] **Step 2: Smoke local**

Run: `docker compose -f backend/compose.yaml -f backend/compose.observability.yaml up -d --build` e, em seguida, `docker compose ... exec prometheus wget -qO- localhost:9090/api/v1/targets`
Expected: os 5 alvos com `"health":"up"`
Run: `docker compose ... exec postgres psql -U grafana_reader -d socio_digital -c "select count(*) from observabilidade.operacoes"` (com a senha do `.env`) e `... -c "select * from accounts"`
Expected: o primeiro responde; o segundo dá `permission denied`
Run: `curl -s -o /dev/null -w '%{http_code}' localhost:3000/api/metrics`
Expected: `404`

- [ ] **Step 3: Commit**

```bash
git add backend/compose.observability.yaml backend/observabilidade frontend/nginx.conf backend/.env.example backend/.env.prod.example
git commit -m "feat(observabilidade): overlay com Prometheus, exportadores e usuário de leitura"
```

---

### Task 8: Grafana provisionado (fontes de dados e painéis)

**Files:**
- Create: `backend/observabilidade/grafana/provisioning/datasources/fontes.yaml`,
  `backend/observabilidade/grafana/provisioning/dashboards/painéis.yaml`,
  `backend/observabilidade/grafana/dashboards/{visao-geral,erros,tempo-de-resposta,ia,infra}.json`
- Modify: `backend/compose.observability.yaml` (volumes e `GF_*` do serviço `grafana`)

**Interfaces:**
- Consumes: métricas das Tasks 1, 2, 3 e 5; views da Task 4.
- Produces: fontes `Prometheus` (uid `prometheus`) e `Postgres` (uid `postgres`, usuário `grafana_reader`), e os 5 painéis da seção "Painéis" da spec, com uid estável (`sd-visao-geral` etc.).

Ambiente do Grafana: `GF_SECURITY_ADMIN_PASSWORD=${GRAFANA_ADMIN_PASSWORD:?...}`, `GF_USERS_ALLOW_SIGN_UP=false`, `GF_AUTH_ANONYMOUS_ENABLED=false`, `GF_ANALYTICS_REPORTING_ENABLED=false`. Painéis com `editable: false` no provedor (o arquivo é a fonte da verdade). No painel de tempo de resposta, as consultas SQL separam as operações pela coluna `com_esclarecimento` de `observabilidade.operacoes` (Task 4).

- [ ] **Step 1: Subir e conferir**

Run: `docker compose ... up -d grafana` e `curl -s -u admin:$GRAFANA_ADMIN_PASSWORD localhost:3001/api/search?type=dash-db`
Expected: os 5 uids
Run: `curl -s -u admin:... localhost:3001/api/datasources/uid/postgres/health` e o mesmo para `prometheus`
Expected: `"status":"OK"` nos dois

- [ ] **Step 2: Conferência visual**

Abrir `http://localhost:3001`, fazer uma pergunta ao assistente pelo frontend e confirmar no painel "Tempo de resposta" a espera na fila, o processamento e as etapas (critério 5 da spec).

- [ ] **Step 3: Commit**

```bash
git add backend/observabilidade/grafana backend/compose.observability.yaml
git commit -m "feat(observabilidade): Grafana provisionado com fontes e cinco painéis"
```

---

### Task 9: Alertas por e-mail

**Files:**
- Create: `backend/observabilidade/grafana/provisioning/alerting/{contato.yaml,politicas.yaml,regras.yaml}`
- Modify: `backend/compose.observability.yaml` (`GF_SMTP_*`)

**Interfaces:**
- Consumes: métricas das Tasks 1, 3 e 5.
- Produces: ponto de contato `email-equipe` (destinatários `${ALERT_EMAILS}`), política padrão com `repeat_interval: 4h` e envio de normalização, e as 7 regras da spec:

| Regra | Expressão |
| --- | --- |
| Serviço fora do ar | `min(up) == 0 or min(sd_dependency_up) == 0`, por 3 min |
| Worker parado | `sd_rq_workers == 0`, por 3 min |
| Fila travada | `sd_operation_oldest_queued_seconds{kind="assistant.answer"} > 900`, por 5 min |
| Dispatcher travado | `time() - sd_dispatcher_last_cycle_timestamp_seconds > 120` |
| Taxa de erro alta | `sum(rate(sd_http_requests_total{status_class="5xx"}[10m])) / sum(rate(sd_http_requests_total[10m])) > 0.05 and sum(increase(sd_http_requests_total[10m])) >= 20` |
| LLM falhando | `sum(increase(sd_dependency_errors_total{dependency="llm"}[10m])) + sum(sd_agent_step_errors_recent) > 5` |
| Cota global perto do fim | `sd_ai_quota_global_used > 0.8 * <RATE_LIMIT_AI_GLOBAL_PER_DAY>` (valor injetado por variável de ambiente no provisionamento) |

SMTP: `GF_SMTP_ENABLED=true`, `GF_SMTP_HOST=${SMTP_HOST}:${SMTP_PORT}`, `GF_SMTP_USER`, `GF_SMTP_PASSWORD`, `GF_SMTP_FROM_ADDRESS=${SMTP_FROM}`. No dev, `mailpit:1025` com `GF_SMTP_SKIP_VERIFY=true`.

- [ ] **Step 1: Subir e conferir o provisionamento**

Run: `curl -s -u admin:... localhost:3001/api/v1/provisioning/alert-rules | jq length`
Expected: `7`

- [ ] **Step 2: Disparar de verdade (critério 3 da spec)**

Run: `docker compose ... stop worker`, esperar ~5 min, abrir o Mailpit (`localhost:8025`)
Expected: e-mail "Worker parado"; depois de `docker compose ... start worker`, e-mail de normalização.

- [ ] **Step 3: Commit**

```bash
git add backend/observabilidade/grafana/provisioning/alerting backend/compose.observability.yaml
git commit -m "feat(observabilidade): sete alertas por e-mail provisionados"
```

---

### Task 10: Deploy com `OBSERVABILIDADE=true` e documentação

**Files:**
- Modify: `scripts/deploy-linux.sh`, `backend/README.md`, `docs/deploy-azure.md`
- Test: `scripts/` (se houver testes do script; senão, verificação manual abaixo)

**Interfaces:**
- Consumes: overlay (Tasks 7 a 9).
- Produces: com `OBSERVABILIDADE=true` em `backend/.env.prod`, o array `prod` inclui `-f backend/compose.observability.yaml` (somado ao `compose.azure.yaml` quando houver `DOMINIO_PUBLICO`), e o script exige `GRAFANA_ADMIN_PASSWORD`, `GRAFANA_READER_PASSWORD` e `ALERT_EMAILS` na mesma checagem de variáveis obrigatórias que já existe. Desligado, o comportamento é idêntico ao atual.

Documentação:
- `backend/README.md`, seção nova "Observabilidade com Grafana": subir o overlay, abrir `localhost:3001`, onde ficam painéis e alertas, como testar um alerta (parar o worker), como trocar a senha do `grafana_reader` (editar o `.env` e subir de novo).
- `docs/deploy-azure.md`: ligar `OBSERVABILIDADE=true`, abrir com `ssh -L 3001:localhost:3001 <usuário>@<vm>` e `http://localhost:3001`; e um lembrete de que o Grafana nunca recebe hostname público nesta entrega.

- [ ] **Step 1: Verificar o script**

Run: `bash -n scripts/deploy-linux.sh` e `shellcheck scripts/deploy-linux.sh` (se instalado)
Expected: sem erro novo
Run: com um `.env.prod` de teste contendo `OBSERVABILIDADE=true` e sem `GRAFANA_ADMIN_PASSWORD`, rodar o script até a checagem
Expected: para com a mensagem de variável obrigatória faltando

- [ ] **Step 2: Rodar a suíte completa**

Run: `cd backend/api && pytest -q` (com os serviços de teste no ar para `tests/mvp`)
Expected: tudo passa

- [ ] **Step 3: Commit**

```bash
git commit -am "feat(deploy): observabilidade opcional na VM e guia do Grafana"
```
