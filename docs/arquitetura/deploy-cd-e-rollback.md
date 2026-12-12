# Pipeline de CD e Protocolo de Rollback — Sócio Digital

> **Responsável:** Ingrid Soares (Frente de DevOps & MLOps)  
> **Referência:** Issue E4.4 (Etapa 4: Produção)  
> **Status:** Implementado e Operacional  

---

## 1. Visão Geral da Arquitetura de Entrega Contínua (CD)

O pipeline de Continuous Deployment (CD) do **Sócio Digital** automatiza a publicação de imagens de contêiner e a implantação da stack unificada (**API FastAPI, Worker Assíncrono, Dispatcher, Frontend React/Vite, Qdrant, PostgreSQL, Redis e S3**) entre os ambientes de homologação (*staging*) e produção (*production*).

```
   [Push / Merge na main]
            │
            ▼
   ┌──────────────────────────────────────────────┐
   │ CI - Integração Contínua (ci.yml)            │
   │  • Linter (Ruff)                             │
   │  • Testes Unitários e Integração (Pytest)    │
   │  • RAG Quality Gate (Regressão e Fidelidade) │
   │  • Build e Testes do Frontend                │
   └──────────────────────┬───────────────────────┘
                          │ (com sucesso)
                          ▼
   ┌──────────────────────────────────────────────┐
   │ CD - Build e Publicação de Imagens (cd.yml)  │
   │  • Build multi-stage (API e Frontend)        │
   │  • Publicação no GitHub Container Registry   │
   │    (ghcr.io/sociodigital-official/res-ia-challenge-2) │
   └──────────────┬───────────────────────────────┘
                  │
         ┌────────┴────────┐
         │                 │
         ▼                 ▼
 ┌───────────────┐ ┌───────────────────────────────────┐
 │ Staging       │ │ Produção (Auto)                   │
 │ Só disparo    │ │  • Deploy a cada merge na main    │
 │ manual        │ │  • Backup e conferência da versão │
 └───────────────┘ └───────────────────────────────────┘
```

---

## 2. Ambientes e Estratégia de Promoção

| Ambiente | Gatilho de Deploy | URL / Endpoint | Requisitos de Aprovação |
| :--- | :--- | :--- | :--- |
| **Staging (Homologação)** | Disparo manual via workflow | Variável `PUBLIC_URL` do environment | Nenhuma |
| **Production (Produção)** | Automático após sucesso do CI na branch `main`, push de tag de versão (`v*.*.*`) ou disparo manual via workflow | VM da Azure com Caddy servindo HTTPS (variável `PUBLIC_URL`) | Nenhuma: o CI verde e a revisão do PR são o portão. Para voltar a exigir aprovação, ative **Required reviewers** no GitHub Environment `production` |

**Como o deploy chega ao servidor.** Os jobs de deploy e rollback entram na VM por SSH (`scripts/deploy-ssh.sh`), atualizam o clone na `main` e rodam `scripts/deploy-remoto.sh`, que:

1. faz o backup do PostgreSQL (`pg_dump` comprimido em `~/backups-socio-digital`, mantendo os 7 últimos) e cancela o deploy se o backup falhar;
2. sobe a tag pedida com o mesmo `scripts/deploy-linux.sh` do deploy manual (`compose.prod.yaml` + `compose.azure.yaml`; o `migrate` roda o Alembic antes da API);
3. confere em `/api/version` se o `commit_sha` no ar é o commit publicado, e falha o job se não for.

O alvo de cada ambiente vem dos secrets `DEPLOY_HOST`, `DEPLOY_USER`, `DEPLOY_SSH_KEY` e `DEPLOY_KNOWN_HOSTS` do GitHub Environment ([configuração no guia da Azure](../deploy-azure.md#7-deploy-pelo-github-actions)). Hoje há uma única VM, cadastrada em `production`. O `staging` sem servidor só valida o compose e registra um aviso no resumo do job: ele não declara um deploy que não aconteceu.

---

## 3. Visibilidade da Versão Implantada na API

Para cumprir o critério de rastreabilidade em tempo de execução, a API expõe os seguintes endpoints públicos de diagnóstico:

### `GET /version`
Retorna a versão do software, o hash SHA do commit Git exato que foi compilado, o ambiente e o timestamp:
```json
{
  "version": "v1.2.0",
  "commit_sha": "50e33256030c...",
  "environment": "production",
  "build_timestamp": "2026-11-11T18:00:00Z"
}
```

### `GET /health`
Utilizado pelos balanceadores de carga e orquestradores de contêineres para liveness probe:
```json
{
  "status": "ok"
}
```

---

## 4. Orquestração de Produção com Docker Compose

A implantação em staging e produção utiliza o manifesto [`backend/compose.prod.yaml`](../../backend/compose.prod.yaml), que consome imagens pré-compiladas do GitHub Container Registry (GHCR):

* **API Backend:** `ghcr.io/sociodigital-official/res-ia-challenge-2/backend-api:${IMAGE_TAG}`
* **Worker & Dispatcher:** Mesma imagem do backend, garantindo que o worker execute exatamente a mesma versão do código da API.
* **Embeddings:** `ghcr.io/sociodigital-official/res-ia-challenge-2/backend-embeddings:${IMAGE_TAG}` (Qwen3-Embedding-0.6B em CPU, sem Ollama). Na primeira subida baixa o modelo (~1,2 GB) para o volume `embeddings_prod_modelos`.
* **Frontend SPA:** `ghcr.io/sociodigital-official/res-ia-challenge-2/frontend:${IMAGE_TAG}` com proxy reverso Nginx integrado.
* **Geração (LLM):** DeepSeek via API (`LLM_PROVIDER=deepseek`, `GENERATION_MODEL=deepseek-chat`). O Compose não depende de `host.docker.internal` nem de Ollama no host; `OLLAMA_URL` só é usado se alguém optar por `LLM_PROVIDER=ollama`.
* **Persistência de Dados:** Volumes nomeados independentes para PostgreSQL (`postgres_prod_data`), Qdrant (`qdrant_prod_data` e snapshots em `qdrant_prod_snapshots`), Redis, S3 e cache do modelo de embeddings.
* **Healthchecks:** PostgreSQL, Redis, Qdrant (`/readyz`), embeddings e API (`/health`). API e worker só sobem com Qdrant e embeddings saudáveis.

### Subida em ambiente limpo (um comando)

```bash
cp backend/.env.prod.example backend/.env
# Preencha no .env (ou no gerenciador de segredos): POSTGRES_PASSWORD, S3_ACCESS_KEY,
# S3_SECRET_KEY, DEEPSEEK_API_KEY, FRONTEND_URL, ALLOWED_ORIGINS, S3_PUBLIC_ENDPOINT e SMTP_*.
docker compose -f backend/compose.prod.yaml --env-file backend/.env up -d
```

> **Use `backend/.env.prod.example`, não `backend/.env.example`.** O modelo de desenvolvimento traz `COOKIE_SECURE=false`, origens `localhost`, `OLLAMA_URL` apontando para o host e senhas locais. Valores do `.env` têm prioridade sobre os padrões do `compose.prod.yaml`, então copiá-lo deixaria o cookie de sessão sem o atributo `Secure` em produção. O modelo de produção já vem com `COOKIE_SECURE=true` e HTTPS. Em desenvolvimento local por HTTP, continue com `COOKIE_SECURE=false` do `.env.example`.

`POSTGRES_PASSWORD`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` e `DEEPSEEK_API_KEY` são obrigatórias: sem elas o `up` para com mensagem explícita (a API também recusa iniciar com `LLM_PROVIDER=deepseek` sem chave). Nenhum segredo fica versionado. O CI valida o arquivo a cada PR (job *Validacao do Compose de Producao*), incluindo a ausência de `host.docker.internal`.

O serviço `migrate` roda `alembic upgrade head` uma vez antes de `api`, `worker` e `dispatcher`, que só sobem se ele terminar com sucesso. Num ambiente novo, ele cria o esquema completo, inclusive as tabelas do motor fiscal determinístico (`fiscal_rules`, `calculations`).

> **Primeiros passos após a subida**
> * **Acervo (RAG):** a coleção do Qdrant começa vazia. Restaure um snapshot (`scripts/qdrant_snapshot.py`, versionado no DVC) ou rode a ingestão antes de abrir o assistente.
> * **Motor fiscal determinístico:** por decisão do projeto, nenhuma regra vem habilitada. Sem regra revisada, `POST /empresas/{id}/calculos` retorna `rule_unavailable`. Importe e revise as regras pela CLI (`docker compose -f backend/compose.prod.yaml run --rm -v "$PWD/regra.json:/srv/regra.json:ro" api python -m app.fiscal.cli import --file regra.json` e depois `... review`), como descrito em "Registro de regras fiscais" no `backend/README.md`. Os cálculos continuam sempre em código (Decimal), nunca no LLM.

---

## 5. Protocolo de Reversão de Emergência (Runbook de Rollback)

Caso uma nova versão introduza um comportamento anômalo em homologação ou produção, o procedimento de reversão pode ser executado em menos de 2 minutos.

### Método 1: Rollback via Interface do GitHub Actions (Recomendado)

1. Acesse a aba **Actions** no repositório GitHub.
2. Na lista à esquerda, selecione o workflow **CD - Deploy Automatizado (Socio Digital)**.
3. Clique no botão **Run workflow** (canto superior direito).
4. Preencha os parâmetros operacionais:
   * **Ambiente de destino:** `staging` ou `production`
   * **Tag da imagem ou SHA:** Informe a tag estável anterior (ex.: `v1.1.9` ou o hash SHA do commit estável).
   * **Ação operacional:** Selecione `rollback`.
   * **Justificativa:** Informe o motivo (ex.: *Regressão na rota de apuração do Simples*).
5. Clique em **Run workflow** e aprove, se o ambiente pedir. O job faz o backup do banco, baixa as imagens da tag informada e recria os contêineres. Com o SHA completo como tag, ele também confere em `/api/version` se a API voltou para esse commit. A troca derruba a API por alguns segundos, enquanto os contêineres são recriados.

### Método 2: Rollback Manual no Host de Hospedagem (Linha de Comando)

Se o GitHub Actions estiver temporariamente indisponível, entre na VM por SSH e rode o mesmo script que o pipeline usa:

```bash
cd ~/RES-IA-Challenge-2

# Backup do banco, pull e recriação com a tag estável anterior; confere o commit no fim.
IMAGE_TAG=<sha-completo-do-commit-estavel> EXPECTED_SHA=<o-mesmo-sha> bash scripts/deploy-remoto.sh

# Confira a versão ativa
curl -s http://localhost:3000/api/version
```

### Reversão de Esquemas de Banco de Dados (Alembic Downgrade)

Caso o deploy com defeito tenha aplicado uma migração de banco incompatível:

```bash
# Executa o downgrade de 1 revisão na base de dados (na VM, dentro do clone)
docker compose -f backend/compose.prod.yaml --env-file backend/.env.prod run --rm api alembic downgrade -1
```

---

## 6. Checklist de Verificação Pós-Rollback

Após acionar o rollback, valide os seguintes pontos para garantir a recuperação plena:

1. [ ] Resposta HTTP 200 em `curl https://<dominio>/health`.
2. [ ] `commit_sha` e `version` confirmados em `curl https://<dominio>/version`.
3. [ ] Autenticação de usuário e criação de sessão (`POST /access/login`).
4. [ ] Processamento de tarefas na fila assíncrona do Redis pelo worker.
5. [ ] Registro do incidente e da tag revertida no canal de comunicação do Grupo 08.
