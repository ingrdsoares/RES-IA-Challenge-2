# Mapeamento de Entregas e Atuações da Equipe — Grupo 08

> **Projeto:** Sócio Digital: Copiloto de Gestão Fiscal para Pequenos Negócios  
> **Programa:** Residência em Inteligência Artificial (RES-IA) — Challenge 2  
> **Repositório:** [SocioDigital-Official/RES-IA-Challenge-2](https://github.com/SocioDigital-Official/RES-IA-Challenge-2)  
> **Data de Atualização:** Dezembro de 2026  
> **Download do Relatório em PDF:** [status-entregas-equipe-grupo-08.pdf](../entrega/status-entregas-equipe-grupo-08.pdf)

---

## 1. Visão Geral da Divisão da Equipe

O **Grupo 08** organizou o desenvolvimento do projeto em quatro frentes técnicas complementares, integrando engenharia de dados, modelagem de IA, arquitetura de software e governança de MLOps:

```mermaid
flowchart TD
    subgraph Ops["Ops: DevOps & MLOps (Ingrid)"]
        CI["CI/CD & GitHub Pages"]
        Gov["Governança MLOps & Entregáveis"]
    end

    subgraph Arquit["Arquitetura de Soluções (Clara e Nasser)"]
        Topol["Topologia Desacoplada"]
        Etica["Fronteira Ética CRC / LGPD"]
    end

    subgraph Dados["Engenharia de Dados & Dev (Lucas)"]
        Tabelas["Tabelas da LC 123 & CNAEs"]
        Motor["Motor Determinístico Fiscal"]
        API["API REST FastAPI"]
    end

    subgraph IA["Ciência de Dados (Jhessica)"]
        Chunking["Chunking Hierárquico"]
        NER["NER Fiscal & Query Expansion"]
        RAG["Vector Store & RAGService"]
        Eval["Avaliação de Fidelidade (5/5)"]
    end

    Ops --> Arquit
    Arquit --> Dados
    Arquit --> IA
    Dados <--> IA
    IA --> API
```

---

## 2. Detalhamento das Entregas por Integrante

### 1. Jhessica — Ciência de Dados
> **Foco:** Modelagem do RAG factual com legislação tributária, extração de entidades fiscais (NER fiscal), engenharia de prompts com guardrails e avaliação de fidelidade.

#### Arquivos e Módulos Entregues no Código:
* [`src/rag/chunker.py`](../../src/rag/chunker.py): **Chunking Hierárquico Jurídico** — particionamento de leis e resoluções respeitando Artigos, Parágrafos e Incisos, com injeção de contexto (*Context Injection*) para eliminar chunks órfãos e normalização de quebras de linha (`\r\n` -> `\n`) para robustez em ambientes heterogêneos.
* [`src/rag/vector_store.py`](../../src/rag/vector_store.py): **Vector Store Híbrido** — persistência em SQLite com busca por similaridade de cosseno (embeddings densos) combinada com correspondência léxica ponderada e fallback gracioso sem internet.
* [`src/rag/ingest.py`](../../src/rag/ingest.py): **Pipeline de Ingestão Vetorial** — conversão automatizada dos documentos legais de `data/raw/` para o índice processado `data/processed/vector_index.db`.
* [`src/rag/entity_extractor.py`](../../src/rag/entity_extractor.py): **Extrator de Entidades Fiscais (NER Fiscal)** — identificação de intenções tributárias, extração de códigos CNAE, CNPJs, valores monetários em R$, alíquotas e expansão de queries com sinônimos legais.
* [`src/rag/prompts.py`](../../src/rag/prompts.py) e [`backend/api/app/models.py`](../../backend/api/app/models.py): **Engenharia de Prompts e Guardrails Calibrados** — diretrizes de *Zero Alucinação*, imposição mandatória de planos em 3 passos, citação de fontes oficiais, abstenção proativa contra fraudes e disclaimer legal do CRC. Inclui calibração fina de `ESCLARECIMENTO_PROMPT` para evitar falsos positivos de esclarecimento em direitos/vedações em tese (ex.: restituição MEI e créditos de ICMS).
* [`src/rag/service.py`](../../src/rag/service.py): **`RAGService` e `RespostaCopiloto`** — orquestrador central que une a busca vetorial da lei com o motor determinístico em Python.
* [`backend/api/app/esclarecimento.py`](../../backend/api/app/esclarecimento.py): **Módulo Determinístico de Esclarecimento** — guardrail léxico com 100% de precisão (28/28 casos) que detecta perguntas vagas ou desprovidas de contexto antes do acionamento de modelos generativos.

#### Documentação e Métricas de Avaliação Entregues:
* [`docs/avaliacao/metricas-avaliacao-rag.md`](../avaliacao/metricas-avaliacao-rag.md): **Avaliação Experimental do Copiloto RAG & Guardrails** — formalização dos benchmarks nos datasets oficiais (15 casos canônicos e 30 casos ampliados), destacando a Seção 5.3 sobre o Trade-off de Guardrails (100% esclarecimento, 90% abstenção ética) e a política ótima de `slots=6` com *retry* em caso de recusa inicial, reduzindo falsas recusas em até 33%.
* [`docs/entrega/entrega2_semana3_llm_rag.pdf`](../entrega/entrega2_semana3_llm_rag.pdf): Relatório Comparativo LLM x RAG evidenciando a eliminação de alucinações tributárias com o RAG.

#### Suítes de Validação e Testes Entregues:
* [`test_pipeline.py`](../../test_pipeline.py): 4 casos canônicos de recuperação vetorial (**100% de sucesso**).
* [`test_entity_extractor.py`](../../test_entity_extractor.py): 5 casos de extração de entidades fiscais + teste de integração tripla (**100% de sucesso**).
* [`test_rag_service.py`](../../test_rag_service.py): 5 cenários de governança, fidelidade (*faithfulness*) e abstenção ética (**100% de sucesso**).
* **Suíte Completa de RAG e Guardrails no Backend (88 testes aprovados):**
  * `backend/api/tests/test_guardrails.py` e `test_esclarecimento.py`: 28 testes canônicos de guardrails e pedidos de esclarecimento (**100% de sucesso**).
  * `backend/api/tests/test_citacoes_normas.py`, `test_sinonimos.py`, `test_lgpd_sanitizer.py`, `test_trecho_seguinte.py`, `test_compostas.py`, `test_assistant_extractor.py`: testes unitários e de integração de extração, sanitização LGPD e citação legal.

---

### 2. Lucas — Engenharia de Dados & Desenvolvimento (Dev)
> **Foco:** Ingestão de dados fiscais estruturados, modelagem de CNAEs e tabelas do Simples Nacional, motor de cálculo determinístico e base da API.

#### Arquivos e Módulos Entregues no Código:
* [`data/raw/tabelas_simples_nacional.json`](../../data/raw/tabelas_simples_nacional.json): Catalogação das 30 faixas fiscais oficiais dos Anexos I, II, III, IV e V da Lei Complementar nº 123/2006.
* [`data/raw/cnaes_base.json`](../../data/raw/cnaes_base.json): Base saneada de 46 CNAEs com flags de elegibilidade ao MEI e sujeição ao Fator R.
* [`src/fiscal/ingest.py`](../../src/fiscal/ingest.py): Pipeline de saneamento e carga dos dados fiscais para o banco relacional SQLite `data/processed/fiscal.db`.
* [`src/fiscal/repository.py`](../../src/fiscal/repository.py): Camada de acesso a dados fiscais com motor de busca textual FTS5 (*Full-Text Search*) para identificação rápida de atividades.
* [`src/fiscal/calculator.py`](../../src/fiscal/calculator.py): **Motor Determinístico de Regras Fiscais** — cálculo matemático exato da alíquota efetiva, razão do Fator R ($\ge 28\%$), segregação de tributos e diagnóstico de desenquadramento de MEI por faturamento excessivo ($> 20\%$).
* [`src/fiscal/models.py`](../../src/fiscal/models.py): Modelagem de entidades (`CNAEItem`, `CalculoSimplesResultado`, `SimulacaoComparativaResultado`).
* [`backend/api/app/main.py`](../../backend/api/app/main.py) e [`backend/api/Dockerfile`](../../backend/api/Dockerfile): API REST com FastAPI, endpoints de negócio e saúde (`/health`, `/ready`).

#### Documentação e Pesquisa Entregues:
* [`docs/dados/exploracao-dados.md`](../dados/exploracao-dados.md): Levantamento e catalogação detalhada das fontes públicas oficiais (Receita, Planalto, IBGE, Portal do Simples Nacional).
* [`docs/arquitetura/crawler-arquitetura.md`](../arquitetura/crawler-arquitetura.md): Desenho arquitetural do coletor por fonte para atualização contínua de bases normativas.
* [`test_fiscal.py`](../../test_fiscal.py): Suíte de testes determinísticos de alíquotas com 6 casos canônicos (**100% de sucesso**).

---

### 3. Clara e Nasser — Arquitetura de Soluções
> **Foco:** Topologia da arquitetura, contratos de serviço, desacoplamento estrito entre cálculo determinístico e LLM, segurança/LGPD e fronteira ética com o CRC.

#### Diretrizes e Entregas Arquiteturais:
* [`docs/arquitetura/arquitetura.md`](../arquitetura/arquitetura.md): **Topologia Desacoplada em Camadas** — divisão estrita entre Camada de Dados (Lucas), Camada de Inteligência/RAG (Jhessica) e Camada de Serviços/Backend (Lucas).
* **Diretriz de Ouro do Sistema:** Estabelecimento da regra mandatória de que o modelo de linguagem generativo **nunca** faz contas matemáticas de forma livre, consumindo sempre os resultados do motor em código Python.
* **Fronteira Ética e Regulatória:** Definição arquitetural dos limites do copiloto em relação ao Conselho Regional de Contabilidade (CRC), garantindo que a ferramenta atue no letramento e organização sem incorrer no Decreto-Lei nº 9.295/1946.
* **Requisitos Não Funcionais (RNFs):** Modelagem de autenticação com isolamento multi-tenant (RNF01), conformidade com a LGPD (RNF02), tratamento explícito de incertezas (RNF04) e metas de latência de inferência (RNF08).

---

### 4. Ingrid — Ops (DevOps & MLOps)
> **Foco:** Configuração e esteiras de CI/CD, governança de modelos/dados (MLflow/DVC), infraestrutura, GitHub Pages e consolidação dos entregáveis.

#### Entregas de Infraestrutura e Governança:
* [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml): **Esteira de Integração Contínua e Quality Gate MLOps** — linters (Ruff), testes de integração (PostgreSQL/Redis), validação DVC, smoke test Docker e Quality Gate de RAG (`rag-quality-gate` — Issue E2.7) com trava de regressão para fidelidade factual (zero alucinação >= 99%) e robustez ética (100%).
* [`.github/workflows/pages.yml`](../../.github/workflows/pages.yml): Esteira automatizada de publicação contínua no GitHub Pages a partir da branch `main`.
* **Portal Docs-as-Code (Docsify):** Configuração da documentação interativa com renderização nativa de diagramas Mermaid e leitura acessível ([sociodigital-official.github.io/RES-IA-Challenge-2/](https://sociodigital-official.github.io/RES-IA-Challenge-2/)).
* [`scripts/check_rag_regression.py`](../../scripts/check_rag_regression.py) & [`scripts/log_mlflow_benchmark.py`](../../scripts/log_mlflow_benchmark.py): Scripts automatizados de auditoria de regressão e registro no MLflow.
* **Governança de Dados com DVC:** Versionamento de bases geradas (`data/processed/fiscal.db.dvc` e `data/processed/vector_index.db.dvc`).
* [`docs/projeto/definicao-projeto.md`](definicao-projeto.md): **Pacote Completo de Definição do Projeto** — formulação do problema, Essential Question, mapa de stakeholders, personas detalhadas (Carlos MEI, Mariana ME, Rafael contador), matriz de riscos/mitigações e catálogo de 12 requisitos funcionais e 10 não funcionais.
* [`docs/projeto/guiding-questions.md`](guiding-questions.md): Fundamentação conceitual de qualidade de vida vinculada ao estresse financeiro-tributário e fluxo consultivo de tomada de decisão.
* [`docs/arquitetura/devops-mlops.md`](../arquitetura/devops-mlops.md): Planejamento da esteira de MLOps com versionamento de dados fiscais (DVC), monitoramento de métricas de fidelidade (MLflow/Ragas) e conteinerização.
* [`docs/arquitetura/adr-001-hospedagem-e-custo-ia.md`](../arquitetura/adr-001-hospedagem-e-custo-ia.md): **ADR 001 de Hospedagem & Custos de IA (Issue E4.1)** — formalização do TCO de inferência e comprovação de economia de 94% a 99% com APIs gerenciadas.
* [`backend/compose.prod.yaml`](../../backend/compose.prod.yaml) & [`backend/.env.prod.example`](../../backend/.env.prod.example): **Compose de Produção (Issue E4.2)** — stack completa sobe com um comando a partir das imagens do GHCR, com healthchecks, serviço `migrate` (Alembic) antes da API, embeddings próprios, DeepSeek como LLM, segredos obrigatórios sem valor versionado e modelo de `.env` de produção com `COOKIE_SECURE=true` e HTTPS.
* [`.github/workflows/ci.yml`](../../.github/workflows/ci.yml): **CI com Imagens e Qdrant (Issue E4.3)** — testes de integração contra um Qdrant real, build das imagens da API e dos embeddings com cache, validação do compose de produção a cada PR e resumo com o tempo de cada job.
* [`docs/arquitetura/deploy-cd-e-rollback.md`](../arquitetura/deploy-cd-e-rollback.md): **Pipeline de CD & Rollback (Issue E4.4)** — publicação das imagens no GHCR e deploy real na VM da Azure por SSH (`scripts/deploy-ssh.sh` e `scripts/deploy-remoto.sh`): backup do PostgreSQL antes de cada deploy, subida com o `deploy-linux.sh` e conferência do commit em `/version`, com rollback pelo mesmo caminho. Produção exige aprovação no GitHub Environment `production`. Validado na VM em 10/12/2026: a conferência de versão barrou um deploy com commit `unknown` e, após a correção, o deploy seguinte passou com backup e commit confirmado.
* [`docs/arquitetura/seguranca-e-rate-limit.md`](../arquitetura/seguranca-e-rate-limit.md): **Segurança de API & Rate Limiting (Issue E4.5)** — rate limiting atômico via Redis e middleware de security headers.
* [`docs/arquitetura/lgpd-e-privacidade.md`](../arquitetura/lgpd-e-privacidade.md): **Conformidade com a LGPD e Privacidade (Issue E4.6)** — política de privacidade para MEI, termos de uso, isolamento de PII e sanitizador automático de logs (`app.sanitizer`).
* [`docs/arquitetura/modelagem-ameacas.md`](../arquitetura/modelagem-ameacas.md): **Modelagem de Ameaças do Sistema (Issue E4.12)** — matriz STRIDE e OWASP Top 10 for LLM Applications (2025).
* [`docs/arquitetura/plano-resposta-incidentes.md`](../arquitetura/plano-resposta-incidentes.md): **Plano de Resposta a Incidentes e Continuidade (Issue E4.13)** — SOPs para contenção de alucinação fiscal, vazamento de PII e simulação de continuidade.
* [`docs/entrega/entrega2_semana3_llm_rag.pdf`](../entrega/entrega2_semana3_llm_rag.pdf): **Relatório Comparativo LLM x RAG (Semana 3)** — relatório técnico executivo de 6 páginas com benchmark experimental, métricas e comprovação da superioridade do RAG com motor fiscal.
* [`docs/entrega/entregaveis-challenge-2-grupo-08-final.pdf`](../entrega/entregaveis-challenge-2-grupo-08-final.pdf): Diagramação, compilação e versionamento dos relatórios formais consolidados da semana.

---

## 3. Matriz de Integração dos Componentes

| Componente | Responsável Principal | Componentes Dependentes | Status de Integração |
| :--- | :---: | :--- | :---: |
| **Bases Fiscais e CNAEs** | Lucas | Consumido pelo `FiscalCalculator` e `TaxEntityExtractor` | Integrado e testado |
| **Motor Determinístico Fiscal** | Lucas | Consumido pelo `RAGService` de Jhessica | Integrado e testado |
| **Pipeline e Vector Store** | Jhessica | Consumido pelo `RAGService` para grounding legal | Integrado e testado |
| **Extrator de Entidades (NER)** | Jhessica | Conecta perguntas de usuários aos dados do Lucas | Integrado e testado |
| **RAGService & Guardrails Calibrados** | Jhessica | Base para os endpoints FastAPI do Lucas | Integrado e testado (88 testes) |
| **Métricas e Trade-off de Avaliação** | Jhessica | Referência para auditoria de MLOps de Ingrid | Documentado e validado |
| **Topologia e Diretrizes Éticas** | Clara e Nasser | Implementadas no `RAGService` e `FiscalCalculator` | 100% aderente |
| **Documentação & GitHub Pages** | Ingrid | Hospeda relatórios, PDFs e entregáveis de todas as frentes | Ativo e automatizado |
| **CI/CD Quality Gate & MLOps** | Ingrid | Protege a branch `main` contra regressões e alucinações | Integrado no GitHub Actions |

---

## 4. Entregas Recentes Concluídas e Próximos Passos

### Concluído na `main` (Etapas 3 e 4)
1. **Frontend Completo (Etapa 3):** Aplicação React/Vite (`frontend/`) com autenticação, perfil da empresa, painel/termômetro de faturamento mensal, tarefas/obrigações com lembretes, biblioteca de normas, leitor lateral de citações e assistente multimodal.
2. **Assistente Multiagente e Multimodal:** Fluxo supervisor/jurídico/fiscal/planejamento/síntese com leitura de guia DAS (`deepseek-flash`) e extrator determinístico de DASN-SIMEI em PDF.
3. **Produção e Observabilidade (Etapa 4):** Migração oficial para DeepSeek + serviço próprio de embeddings (`backend/embeddings`), `backend/compose.prod.yaml`, integração com Langfuse e versionamento de snapshots Qdrant via DVC/DagsHub.

### Próximos Passos Evolutivos
1. **Revisão Fiscal Independente:** Concluir a conferência humana (`revisao_independente.xlsx`) para ampliar fontes equivalentes no benchmark de 81 perguntas.
2. **Fine-Tuning de Recuperação e Reranker:** Executar o plano em [`docs/avaliacao/plano-fine-tuning-2026-11-18.md`](../avaliacao/plano-fine-tuning-2026-11-18.md) para elevar Recall@8 e MRR.
3. **Integrações Fiscais Oficiais:** Conectar consultas autenticadas (RFB/SEFAZ/NFS-e) mediante credenciais e autorização do usuário.
