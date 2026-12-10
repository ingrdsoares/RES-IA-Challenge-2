# Observabilidade com Grafana: levantamento de requisitos e endpoints

**Data:** 10/12/2026 · **Tamanho:** projeto (instrumentação da API, do dispatcher e do worker, uma
migração, um overlay do compose com a stack de observabilidade, painéis e alertas versionados)

## Intenção

Saber, sem abrir logs nem entrar na VM, **quais erros aconteceram, se algum serviço tem problema
e quanto tempo o sistema leva para responder**, e ser avisado por e-mail quando algo exigir ação.
A integração tem que ser sustentável: painéis, fontes de dados e alertas ficam no repositório,
sobem com o compose e não dependem de configuração manual no Grafana.

Quem usa: a equipe que mantém o Sócio Digital (desenvolvimento e operação).

## Objetivos

1. **Está no ar?** Estado de cada serviço: API, worker, dispatcher, Postgres, Redis, Qdrant,
   embeddings, reranker (quando ligado), provedor de LLM e Langfuse.
2. **Erros:** taxa de 4xx/5xx por rota, falhas de dependência (timeout × indisponível), operações
   que falharam após as tentativas (por tipo) e etapas de agente com erro.
3. **Tempo de resposta:** latência HTTP por rota (mediana, p95) e, principalmente, o tempo total da
   pergunta ao assistente (fila → etapas → resposta), que é o que o usuário sente.
4. **Saúde da IA:** consultas sem fonte/abstenção, avaliações "não útil" e motivos, tokens por
   etapa e consumo da cota diária de LLM.
5. **Alertas por e-mail** para o que exige ação, usando o SMTP que o projeto já configura.

## Fora do escopo

- Traces distribuídos (Tempo) e centralização de logs (Loki): ficam preparados (ver "Evolução"),
  não implantados.
- Substituir o Langfuse: ele continua sendo a ferramenta de traces e prompts de LLM.
- Métricas do frontend (Web Vitals, erros de JavaScript).
- Alta disponibilidade da própria stack de observabilidade.

## Anti-objetivos (falha mesmo se "funcionar")

- `/metrics` ou qualquer exportador acessível pela internet.
- Rótulo de métrica ou consulta do Grafana que identifique conta, empresa, e-mail, conversa ou
  conteúdo (LGPD). Rotas aparecem pelo **modelo** (`/operacoes/{operation_id}`), nunca pelo
  caminho real com UUID.
- Painéis e alertas criados à mão no Grafana e perdidos ao recriar o contêiner.
- Instrumentação que derruba ou atrasa uma requisição quando a observabilidade falha.
- Alertas demais: e-mail que ninguém lê é igual a não ter alerta.

## Como está hoje

| Item | Situação |
| --- | --- |
| `GET /health` (API, embeddings, reranker) | Liveness simples, usado pelos healthchecks do compose. |
| `GET /ready` (API) | Verifica Qdrant, coleção, modelos e prompts do Langfuse. Não verifica Postgres nem Redis e responde só ready/503, sem dizer qual dependência falhou. |
| `GET /version` | Versão, commit, ambiente. |
| `rag_consultas` / `rag_avaliacoes` | Telemetria sem conteúdo do `/rag/query` (status, latência, fontes) e útil/não útil. |
| `GET /rag/metricas` | Agregado diário para admins (`ADMIN_EMAILS`), até 93 dias. |
| `agent_runs` / `agent_steps` | Status, tentativas, modelo, versão de prompt, `usage` (tokens) e erro por etapa. **Sem horário de início/fim**: não dá para medir duração de etapa. |
| `operations` | Fila durável (outbox). Tem `created_at`, `dispatched_at`, `attempts`, `status`, `error`. **Sem horário de início/fim**. |
| Worker / dispatcher | Sem healthcheck nem métricas: se o worker cair, a fila para em silêncio. |
| `X-Request-ID` | Gerado/propagado pelo middleware. |
| `LGPDSanitizingFormatter` | Existe em `app/sanitizer.py`, mas não está ligado ao logging da aplicação. |
| Langfuse | Traces de LLM e prompts versionados. |

## Restrições encontradas no código e na infraestrutura

1. **O nginx do frontend repassa todo `/api/*` para `api:8000`** (`frontend/nginx.conf`). Um
   `/metrics` na porta 8000 ficaria público pelo túnel da Cloudflare.
2. **O worker do RQ executa cada tarefa num processo filho** (`Worker(...).work()` faz fork).
   Contadores do `prometheus_client` em memória no filho se perdem ao fim da tarefa. Métricas do
   processamento precisam vir do banco (fonte durável) ou do modo multiprocesso.
3. **A API roda num único processo uvicorn** (sem `--workers`): o `prometheus_client` padrão
   serve, sem modo multiprocesso.
4. **VM da Azure com 8 GB e 2 vCPU**, já ocupada por embeddings em CPU, Postgres, Qdrant, Redis e
   SeaweedFS. A stack de observabilidade precisa de limite de memória e retenção curta, e deve
   ser opcional (overlay do compose).
5. **A VM não abre portas**: só o frontend sai pelo túnel da Cloudflare.
6. **LGPD**: telemetria sem conteúdo, como já fazem `rag_consultas` e os traces do Langfuse.

## Abordagens consideradas

| | Como funciona | Troca |
| --- | --- | --- |
| **A. Prometheus + Postgres** (escolhida) | `/metrics` em porta interna na API e no dispatcher; exportadores de Postgres e Redis; `/metrics` nativo do Qdrant; Grafana lê o Prometheus e, por views sem dado pessoal, o Postgres; alerting do Grafana por e-mail. | Mais 4–5 contêineres na VM. Instrumentação simples e madura. |
| B. Só Postgres + endpoints JSON | Novos endpoints de admin no padrão do `/rag/metricas`, lidos pelo plugin Infinity. | Mais barato, mas sem latência HTTP em tempo real, não detecta worker caído e vira dezenas de endpoints feitos à mão. |
| C. OpenTelemetry completo | Coletor OTel → Prometheus, Tempo, Loki; traces da API ao LLM. | Mais completo e mais pesado para a VM; repete parte do Langfuse. |

**Decisão:** A, desenhada para evoluir para C (nomes de métricas no padrão OTel/Prometheus, logs
em JSON com `request_id`).

## Requisitos de endpoints

### E1. `GET /metrics` da API — porta interna 9100 (novo)

- Servido pelo processo da API numa **segunda porta, 9100**, sem `ports:` no compose. Não existe
  na porta 8000, então não há caminho até ele pelo nginx.
- **Sem autenticação própria**: a proteção é de rede (decidido). Token só se o Prometheus vier a
  rodar fora da VM (ex.: Grafana Cloud).
- Fora do rate limit e do middleware de sessão.
- Métricas no catálogo abaixo: requisições, latência, erros, dependências, rate limit, cota e
  status do RAG.

### E2. `GET /ready` da API — detalhado (alteração)

- Passa a verificar também **Postgres** (`SELECT 1`) e **Redis** (`PING`), com timeout curto
  por verificação.
- Corpo com o resultado por dependência, sem mensagens de exceção:
  ```json
  {"status": "degraded",
   "checks": {"postgres": "ok", "redis": "ok", "qdrant": "ok", "embeddings": "ok",
              "llm": "fail", "langfuse": "ok", "reranker": "disabled"}}
  ```
- **Obrigatórias** (as mesmas que o `/ready` já exige hoje, mais Postgres e Redis): `postgres`,
  `redis`, `qdrant` (com coleção compatível), `embeddings`, `langfuse` (prompts). Todas `ok` →
  HTTP 200 com `"status": "ready"`; alguma falha → 503 com `"status": "unavailable"`.
- **Informativas**: `llm` e `reranker`. Falha delas → HTTP **200** com `"status": "degraded"`.
  Motivo: `scripts/deploy-linux.sh` e `deploy-pc.ps1` esperam `/api/ready` responder 200 para dar o
  deploy como bom; uma instabilidade curta da DeepSeek não pode reprovar um deploy. *(Decisão do
  redator.)*
- Os healthchecks do compose usam `/health`, que não muda. Os testes atuais do `/ready` são
  ajustados ao novo corpo; o campo `status` continua existindo.
- **Verificação do LLM sem custo:** nunca uma geração. Com DeepSeek/Gemini, uma chamada gratuita de
  listagem de modelos (prova que o provedor responde e a chave é aceita); com Ollama, `/api/tags`.
  Resultado em cache de 60 s. O sinal de "o LLM está falhando de verdade" vem das chamadas reais,
  em `sd_dependency_errors_total{dependency="llm"}`. *(Decisão do redator.)*
- O resultado de cada verificação também vira a métrica `sd_dependency_up{dependency}`.

### E3. `GET /metrics` do dispatcher — porta interna 9101 (novo)

O dispatcher é um processo único e de longa duração, que já lê `operations` e `agent_steps` a
cada segundo. Ele expõe um **coletor que consulta o banco e o Redis na hora da coleta**:

- fila: tamanho da fila `sd` no RQ, operações por `status` e `kind`, idade da operação
  `queued` mais antiga, contada desde `created_at` e só entre operações que **nunca** passaram por
  `awaiting_data` (esperar o usuário não é fila travada) *(decisão do redator)*;
- workers: quantidade de workers RQ registrados e vivos (registro de workers do RQ no Redis, que
  tem heartbeat), tarefas no `FailedJobRegistry`;
- processamento: contagem de operações concluídas/falhas por `kind`, duração (via E5) e etapas
  de agente por `name`/`status`;
- o próprio dispatcher: horário do último ciclo de despacho (`sd_dispatcher_last_cycle_timestamp`),
  para detectar o laço travado.

Isso resolve a restrição 2 sem modo multiprocesso: o worker não precisa expor porta.

### E4. Healthcheck do worker (alteração no compose, sem endpoint HTTP)

- Healthcheck do contêiner do worker com base no heartbeat do RQ (o worker está no registro do
  Redis com heartbeat recente). Detalhe de implementação com o builder.
- O alerta de "worker parado" vem de E3 (`sd_rq_workers == 0`), não do healthcheck.

### E5. Horários de início e fim no banco (migração, sem endpoint)

Necessário para o objetivo 3 (tempo total da pergunta e por etapa):

- `operations.started_at` e `operations.finished_at`;
- `agent_steps.started_at` e `agent_steps.finished_at`.

Onde preencher: `assistant.answer` **não passa** por `jobs/worker.execute`; vai para
`assistant/agents/executor.execute_run` (`jobs/worker.run_operation`). Os dois caminhos precisam
gravar os horários.

Semântica *(decisão do redator)*:

- `started_at` = **primeira** vez que a operação vai para `running` (só grava se estiver nulo);
  retentativas, `JobDeferred` e reenvio por lease vencido não o alteram.
- `finished_at` = quando chega a estado terminal (`succeeded` ou `failed`).
- Espera na fila = `started_at − created_at`; tempo até a resposta = `finished_at − created_at`.
- Operações que passaram por `awaiting_data` (o run tem `confirmations > 0`) incluem o tempo do
  usuário respondendo: o painel as **separa** ("com esclarecimento") para não distorcer o p95.
- Etapas: `started_at` na primeira tentativa, `finished_at` no estado final da etapa; a duração por
  etapa (`supervisor`, `juridico`, `fiscal`, `sintese` etc.) inclui as retentativas.

Linhas antigas ficam com nulo e são ignoradas.

### E6. Views do Postgres para o Grafana + usuário só de leitura (migração, sem endpoint)

O Grafana lê o Postgres por um usuário `grafana_reader`, com `SELECT` **apenas** em views do
esquema `observabilidade`.

Divisão *(decisão do redator)*: a **migração** Alembic cria o esquema e as views, sem segredo. O
**papel** `grafana_reader`, sua senha e os `GRANT`s ficam num serviço de inicialização do overlay
(`observability-init`, roda e termina), idempotente: cria o papel se não existir e sempre
reaplica a senha do `.env` (`ALTER ROLE ... PASSWORD`), o que torna a rotação um simples
re-`up`. As migrações nunca precisam conhecer essa senha. Nenhuma view expõe `account_id`, `owner_id`, `company_id`,
`conversation_id`, `request_id`, conteúdo ou JSON de `payload`/`result`/`context`.

| View | Colunas |
| --- | --- |
| `observabilidade.rag_consultas` | `created_at`, `status`, `latency_ms`, `sources`, `collection` |
| `observabilidade.rag_avaliacoes` | `created_at`, `useful`, `reason` |
| `observabilidade.operacoes` | `created_at`, `started_at`, `finished_at`, `kind`, `status`, `attempts`, `error` |
| `observabilidade.etapas_agente` | `created_at`, `started_at`, `finished_at`, `name`, `status`, `attempts`, `error`, `model`, `prompt_version`, tokens de entrada/saída extraídos de `usage` |

A senha do `grafana_reader` vem do `.env` (nunca versionada).

### E7. Exportadores de terceiros (configuração, sem código)

| Alvo | Como |
| --- | --- |
| Postgres | `postgres_exporter` (conexões, tamanho, locks, transações) |
| Redis | `redis_exporter` (memória, clientes, chaves de cota/rate limit em agregado) |
| Qdrant | `/metrics` nativo em `qdrant:6333` |
| Embeddings / reranker | Apenas `sd_dependency_up` via E2 nesta entrega; `/metrics` próprio é evolução. |

### E8. `GET /rag/metricas` (sem alteração)

Continua servindo a área administrativa do frontend. **Não** é fonte do Grafana (o Grafana lê as
views de E6).

### E9. Logs estruturados (requisito, sem endpoint)

- Logs da API, worker e dispatcher em JSON numa linha, com `request_id` (e `operation_id` no
  worker), passando pelo `LGPDSanitizingFormatter`, que hoje não está ligado.
- Não há Loki nesta entrega; o objetivo é deixar os logs prontos para ele.

## Catálogo de métricas (Prometheus)

Prefixo `sd_` para métricas próprias. Rótulos **fechados**: só os listados.

| Métrica | Tipo | Rótulos | Origem |
| --- | --- | --- | --- |
| `sd_http_requests_total` | counter | `method`, `route` (modelo), `status_class` (2xx…5xx) | API |
| `sd_http_request_duration_seconds` | histogram | `method`, `route` | API |
| `sd_http_requests_in_progress` | gauge | — | API |
| `sd_dependency_up` | gauge (0/1) | `dependency` | API (E2) |
| `sd_dependency_errors_total` | counter | `dependency`, `kind` (`timeout`, `unavailable`, `incompatible`, `busy`, `prompt`) | API (handler de `DependencyUnavailable`) |
| `sd_rate_limited_total` | counter | `namespace` (`general`, `ai_rag`) | API |
| `sd_ai_quota_rejections_total` | counter | `scope` (`account`, `global`) | API (cota diária) |
| `sd_ai_quota_global_used` | gauge | — | API ou dispatcher (lê a chave global no Redis) |
| `sd_rag_queries_total` | counter | `status` (`answered`, `empty_knowledge_base`, `insufficient_context`, `needs_clarification`, `error`) | API (`/rag/query`) |
| `sd_rag_query_duration_seconds` | histogram | `status` | API |
| `sd_queue_depth` | gauge | `queue` | dispatcher |
| `sd_rq_workers` | gauge | — | dispatcher |
| `sd_rq_failed_jobs` | gauge | — | dispatcher |
| `sd_operations` | gauge | `kind`, `status` | dispatcher |
| `sd_operation_oldest_queued_seconds` | gauge | `kind` | dispatcher |
| `sd_dispatcher_last_cycle_timestamp_seconds` | gauge | — | dispatcher |
| `sd_build_info` | gauge (1) | `version`, `commit`, `environment` | API |

As métricas de processo e de Python (`process_*`, `python_*`) do `prometheus_client` vêm de graça
na API e no dispatcher.

Tokens, avaliações e tempo por etapa ficam no Postgres (E5/E6) e não viram métricas Prometheus:
são dados por evento, consultados por intervalo no Grafana.

## Painéis (provisionados por arquivo)

1. **Visão geral:** semáforo de `sd_dependency_up` e dos alvos do Prometheus (`up`), workers
   vivos, tamanho da fila, taxa de 5xx, p95 da API, versão no ar (`sd_build_info`).
2. **Erros:** 4xx/5xx por rota, falhas de dependência por tipo, operações falhas por `kind`,
   etapas de agente com erro por `name` (Postgres), 429 por namespace.
3. **Tempo de resposta:** p50/p95 por rota; pergunta ao assistente: espera na fila, processamento
   total e duração por etapa (Postgres); latência do `/rag/query` por status.
4. **IA:** distribuição de status do RAG (abstenção/sem fonte), útil × não útil e motivos, tokens
   por etapa e modelo, cota global usada × limite.
5. **Infra:** Postgres, Redis, Qdrant (exportadores), CPU/memória dos processos.

## Alertas por e-mail (Grafana Alerting, provisionados por arquivo)

Valores iniciais são **proposta**; ajustar após uma ou duas semanas de medição.

| Alerta | Condição (proposta) | Por quê |
| --- | --- | --- |
| Serviço fora do ar | `up == 0` ou `sd_dependency_up == 0` por 3 min | Algo parou. |
| Worker parado | `sd_rq_workers == 0` por 3 min | Perguntas ficam presas na fila. |
| Fila travada | `sd_operation_oldest_queued_seconds{kind="assistant.answer"} > 900` por 5 min | Fila parada. 900 s fica acima do prazo de rodada do agente (`AGENT_ROUND_SECONDS=600`), para retentativas e `JobDeferred` não dispararem falso alarme. |
| Dispatcher travado | `time() - sd_dispatcher_last_cycle_timestamp_seconds > 120` | Nada é despachado. |
| Taxa de erro alta | 5xx > 5% das requisições em 10 min (mín. 20 requisições) | Falha generalizada. |
| LLM falhando | `sd_dependency_errors_total{dependency="llm"}` crescendo > N em 10 min | Provedor instável. |
| Cota global perto do fim | `sd_ai_quota_global_used` > 80% de `RATE_LIMIT_AI_GLOBAL_PER_DAY` | Teto de gasto com a DeepSeek. |

- Ponto de contato: e-mail, com SMTP do `.env` (`SMTP_HOST`, `SMTP_USERNAME`, `SMTP_PASSWORD`,
  `SMTP_FROM`) e destinatários em `ALERT_EMAILS`.
- Cada alerta avisa ao disparar e ao normalizar, com repetição no máximo a cada 4 h.
- Latência alta **não** gera e-mail nesta entrega: fica no painel até haver medição para definir
  um limite justo.

## Acesso e segurança (decidido)

- `/metrics` da API (9100), do dispatcher (9101), exportadores, Prometheus: **só rede interna do
  Docker**, sem `ports:`.
- Defesa extra no nginx: `location = /api/metrics { return 404; }`.
- **Grafana** com login próprio (admin pelo `.env`, cadastro desligado, acesso anônimo
  desligado), publicado só em `127.0.0.1:3001` na VM. A equipe abre por **túnel SSH**
  (`ssh -L 3001:localhost:3001 <vm>` e `http://localhost:3001`). Não há hostname público nem passo
  manual no painel da Cloudflare (decidido). Nunca porta aberta na VM.
- Um hostname atrás do Cloudflare Access (para mostrar a quem não tem SSH) fica como evolução,
  não nesta entrega.
- Alternativa futura, se o Grafana sair da VM (Grafana Cloud): Prometheus faz `remote_write`, e
  aí sim entra token.

## Implantação (sustentabilidade)

- Novo overlay `backend/compose.observability.yaml` (Prometheus, Grafana, `postgres_exporter`,
  `redis_exporter`, `observability-init`), usado junto com `compose.prod.yaml` ou `compose.yaml`.
  Opcional: a stack da aplicação sobe sem ele.
- **Na VM da Azure** (decidido): `scripts/deploy-linux.sh` inclui o overlay quando
  `OBSERVABILIDADE=true` no `.env.prod`, do mesmo jeito que já inclui o `compose.azure.yaml`
  quando há `DOMINIO_PUBLICO`. Desligado, o deploy segue exatamente como hoje.
- Limite de memória por contêiner (proposta: Prometheus 512 MB, Grafana 256 MB, exportadores
  64 MB cada) e retenção do Prometheus de 15 dias.
- Tudo versionado em `backend/observabilidade/`: `prometheus.yml`, provisionamento do Grafana
  (fontes de dados, painéis em JSON, regras e ponto de contato de alerta).
- Novas variáveis documentadas em `.env.example` / `.env.prod.example`: `GRAFANA_ADMIN_PASSWORD`,
  `GRAFANA_READER_PASSWORD`, `ALERT_EMAILS`.
- Guia em `backend/README.md` (subir, abrir o Grafana, testar um alerta) e menção no
  `docs/deploy-azure.md`.

## Critérios de aceite

1. Com o overlay ativo, o Grafana abre com os 5 painéis e as duas fontes de dados sem nenhum
   clique de configuração.
2. `curl` em `https://<domínio>/api/metrics` retorna 404; `curl http://api:9100/metrics` de dentro
   da rede do compose retorna as métricas.
3. Parar o worker gera e-mail de "Worker parado" em até ~5 min e de normalização ao religá-lo.
4. Derrubar o Qdrant faz `/ready` responder 503 com `"qdrant": "fail"` e o painel mostrar a
   dependência em vermelho.
5. Uma pergunta ao assistente aparece no painel de tempo com espera na fila, processamento e
   etapas.
6. Nenhuma série do Prometheus e nenhuma view tem rótulo/coluna com UUID de conta, empresa,
   conversa ou request, nem caminho real com UUID (teste automatizado sobre a saída do
   `/metrics` e sobre as colunas das views).
7. Falha do Prometheus ou do Grafana não afeta as rotas da API (a instrumentação não lança
   exceção).
8. Testes existentes de `/health`, `/ready` e telemetria continuam passando (ajustados onde o
   formato do `/ready` mudou).

## Evolução prevista (fora desta entrega)

- Loki + Promtail para os logs JSON de E9.
- OpenTelemetry com Tempo, correlacionando `request_id` → `operation_id` → `trace_id` do run.
- `/metrics` nos serviços de embeddings e reranker (latência por lote).
- Alertas de latência e de qualidade (taxa de "não útil", abstenção) depois da medição.

## Deixado ao builder

- Biblioteca de instrumentação HTTP (`prometheus_client` puro ou `prometheus-fastapi-instrumentator`),
  desde que o rótulo `route` seja o modelo da rota.
- Como servir a porta 9100 no mesmo processo da API (thread do `prometheus_client.start_http_server`
  ou app ASGI separado).
- Buckets dos histogramas (sugestão: 0,05 a 120 s, porque etapas de LLM chegam a minutos).
- Forma exata do healthcheck do worker (E4).
- Layout visual dos painéis.
