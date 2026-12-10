# Backend — Sócio Digital

Backend modular FastAPI com autenticação própria, perfis de empresa, chat persistido,
biblioteca de normas, evidências privadas, tarefas e motor fiscal versionado.
PostgreSQL, Redis, armazenamento S3 e Qdrant rodam no Compose; Qwen é servido pelo
Ollama local. Normas entram por CLI administrativa, sem seed automático. Regras
tributárias reais precisam de revisão humana registrada antes de serem habilitadas.

## Execução no Mac

Pré-requisitos: Docker Desktop iniciado e Ollama instalado diretamente no macOS.
O Ollama nativo usa a GPU Apple via Metal. A configuração inicial usa `qwen3:8b`
quantizado e `qwen3-embedding:0.6b`, para demonstração em M4 com 24 GB.

Baixe os modelos manualmente, uma única vez:

```bash
ollama pull qwen3:8b
ollama pull qwen3-embedding:0.6b
ollama list
```

O Ollama deve estar executando na porta 11434. Use o aplicativo Ollama ou
`ollama serve` se ele ainda não estiver rodando. A API não baixa modelos.

Na raiz do repositório:

```bash
cp backend/.env.example backend/.env
docker compose --env-file backend/.env -f backend/compose.yaml build api worker dispatcher
docker compose --env-file backend/.env -f backend/compose.yaml up -d postgres redis storage qdrant
docker compose --env-file backend/.env -f backend/compose.yaml run --rm api alembic upgrade head
docker compose --env-file backend/.env -f backend/compose.yaml up -d api worker dispatcher
docker compose --env-file backend/.env -f backend/compose.yaml logs -f api
```

Serviços:

| Serviço | Endereço |
| --- | --- |
| API / Swagger | http://localhost:8000/docs |
| Qdrant / dashboard | http://localhost:6333/dashboard |
| S3 local | http://localhost:9000 |
| Ollama no host | http://localhost:11434 |

Dentro do container a API acessa Ollama em `host.docker.internal:11434`.
Se `/ready` retornar 503, confira os logs, `ollama list` e o acesso ao Ollama:

```bash
docker compose -f backend/compose.yaml exec api python -c "import urllib.request; print(urllib.request.urlopen('http://host.docker.internal:11434/api/tags', timeout=5).read().decode())"
```

Se o Docker Desktop não alcançar o Ollama restrito ao loopback, encerre a instância
existente e execute `OLLAMA_HOST=0.0.0.0:11434 ollama serve`, ou execute a API no host,
como abaixo. O bind em `0.0.0.0` também permite acesso pela rede local; use-o apenas
em ambiente local controlado. A API e o Qdrant do Compose são publicados em localhost.

Para parar, preservando a base:

```bash
docker compose -f backend/compose.yaml down
```

Os dados ficam no volume nomeado `socio-digital_qdrant_data`. Não remova esse volume
nem use `down -v` se quiser manter os dados que inserir posteriormente.

## API diretamente no host

Python 3.12 ou superior. Na raiz do repositório:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r backend/api/requirements-dev.txt
docker compose -f backend/compose.yaml up -d qdrant
cd backend/api
../../.venv/bin/python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Pare o serviço `api` do Compose antes, se já estiver usando a porta 8000.
Sem variáveis de ambiente, a execução nativa usa Qdrant em `localhost:6333` e
Ollama em `localhost:11434`. Para carregar um arquivo, passe `--env-file ../.env`
ao Uvicorn e altere `OLLAMA_URL` desse arquivo para `http://localhost:11434`.
O arquivo `.env` não é carregado implicitamente pelo código da aplicação.

## Endpoints legados de RAG

`/rag/query` exige sessão e CSRF. Os exemplos de consulta abaixo devem receber
os cookies e `Origin`/`X-CSRF-Token` obtidos pelo fluxo de autenticação descrito
em Contas e sessões; `/health` e `/ready` permanecem públicos.


```bash
curl http://localhost:8000/health
curl -i http://localhost:8000/ready
curl -X POST http://localhost:8000/rag/query \
  -H 'Content-Type: application/json' \
  -d '{"question":"Quais documentos a base disponibiliza?"}'
```

`GET /health` retorna `{"status":"ok"}` e verifica apenas o processo.
`GET /ready` retorna 200 quando Qdrant, coleção e os dois modelos estão disponíveis;
caso contrário retorna 503. Coleção vazia não impede readiness.
O healthcheck Docker usa `/health`, portanto um container saudável pode ter `/ready` em 503.

`POST /rag/query` aceita somente `question`, texto de 1 a 2.000 caracteres após remover
espaços externos. O backend usa embedding com instrução de recuperação, busca até cinco
trechos e gera a resposta em português, sem thinking e sem histórico de conversa.

Enquanto a coleção estiver vazia, retorna HTTP 200 sem chamar os modelos:

```json
{
  "status": "empty_knowledge_base",
  "answer": "A base de conhecimento está vazia. Adicione documentos para consultar o RAG.",
  "sources": []
}
```

Após alimentação, os outros estados são `insufficient_context`, quando nenhum trecho
utilizável passa pelo limiar e orçamento, e `answered`, com `answer` e `sources`.
As citações `[1]`, `[2]` correspondem à ordem de `sources`; cada referência inclui ID do
ponto, texto efetivamente enviado ao modelo, origem, score e metadados disponíveis.
As fontes mostram o contexto fornecido, sem verificação automática de cada afirmação.
O prompt exige abstenção na falta de fundamento, mas não garante ausência de alucinações.

| HTTP | Comportamento |
| --- | --- |
| 200 | Resposta gerada, base vazia ou contexto insuficiente, identificados por `status` |
| 422 | Corpo inválido, pergunta vazia, longa demais ou campo inesperado |
| 503 | Dependência/modelo indisponível, coleção incompatível ou consulta já em andamento |
| 504 | Timeout de consulta ao Qdrant ou Ollama |

Uma consulta por vez, por processo; execute com um único worker. Pedidos simultâneos
recebem 503 imediatamente. Não há streaming nem retries automáticos. Se uma dependência
falhar no startup, a API continua disponível e tenta novamente nas consultas/readiness.

## Configuração

No Compose, `backend/.env` fornece os valores interpolados. Na execução nativa, exporte
as variáveis ou use `--env-file`. Nenhuma chave de API é necessária.

| Variável | Padrão | Limites / uso |
| --- | --- | --- |
| `QDRANT_URL` | `http://localhost:6333` | HTTP(S); Compose fixa `http://qdrant:6333` |
| `OLLAMA_URL` | `http://localhost:11434` | HTTP(S); Compose usa `http://host.docker.internal:11434` |
| `EMBEDDING_MODEL` | `qwen3-embedding:0.6b` | Modelo exato instalado no Ollama |
| `GENERATION_MODEL` | `qwen3:8b` | Modelo exato instalado no Ollama |
| `COLLECTION_NAME` | `knowledge_base` | Nome da coleção, 1–255 caracteres |
| `EMBEDDING_DIMENSIONS` | `1024` | 32–4096; exige 1024 para o modelo de embedding padrão |
| `TOP_K` | `5` | 1–10; limite antes de descartar payloads inválidos |
| `SCORE_THRESHOLD` | `0.5` | −1 a 1; valor inicial provisório, avaliar com o corpus real |
| `QDRANT_TIMEOUT` | `5` | Segundos por chamada, maior que zero até 120 |
| `OLLAMA_TIMEOUT` | `120` | Segundos por chamada, maior que zero até 600 |
| `NUM_CTX` | `8192` | 8192–40960 tokens de contexto |
| `NUM_PREDICT` | `1024` | 64–1024 tokens de saída |
| `MAX_CONTEXT_CHARS` | `12000` | 1–40960 caracteres de texto recuperado no total |

Além do limite de caracteres, o backend aplica orçamento conservador em bytes UTF-8
ao prompt completo, reservando a saída e 256 tokens para o template. Os trechos são
selecionados por score e podem ser truncados. Isso pode reduzir o contexto disponível;
a latência e a qualidade precisam ser avaliadas quando houver documentos reais.

## Contrato para alimentação posterior

Coleção padrão `knowledge_base`, vetor denso **sem nome**, distância `Cosine`, dimensão
`1024`. A aplicação cria a coleção vazia se estiver ausente. Coleção incompatível é
rejeitada sem apagar ou recriar dados existentes.

Cada ponto deve ter:

- ID Qdrant válido: inteiro sem sinal ou UUID.
- Vetor do texto do trecho gerado pelo **mesmo** `qwen3-embedding:0.6b`, com 1.024 dimensões.
- Payload obrigatório: `text` e `source`, strings não vazias; `source` é URL ou referência
  documental, até 2.048 caracteres.
- Payload opcional: `title` (até 256 caracteres), `document_id`, `chunk_id` (strings),
  `reference_date` e `effective_date` (datas `YYYY-MM-DD` quando conhecidas).

Gere o embedding dos documentos usando somente o texto do trecho, sem instrução.
Na consulta, a aplicação acrescenta a instrução recomendada para Qwen3 Embedding:

```text
Instruct: Given a web search query, retrieve relevant passages that answer the query
Query:<pergunta>
```

Use `truncate=False` também na futura ingestão para detectar trechos grandes demais.
Trocar o modelo de embedding exige reindexar os documentos, mesmo se a dimensão for
igual. Trocar apenas o gerador não exige reindexação. Payloads inválidos são descartados
na busca, com aviso no log, e não chegam ao prompt.

## Testes

Na raiz, com o ambiente virtual instalado:

```bash
.venv/bin/python -m pytest backend/api/tests -m 'not integration' -q
QDRANT_TEST_URL=http://localhost:6333 .venv/bin/python -m pytest backend/api/tests -m integration -q
docker compose -f backend/compose.yaml config --quiet
```

Sem `QDRANT_TEST_URL`, o teste de integração é pulado. O teste cria e remove apenas
uma coleção temporária `test_rag_<uuid>` com vetores sintéticos; não altera a coleção
da aplicação. Os testes de Ollama usam o SDK real com transporte HTTP controlado.
Sem modelos instalados e documentos, não é possível avaliar geração e recuperação
semântica reais; a entrega valida os contratos, integrações e o estado de base vazia.

## Avaliação automatizada

A CLI separada de avaliação, ROUGE-L, BERTScore, bootstrap e Excel está documentada em
[evaluation/README.md](evaluation/README.md). Não altera o fluxo de produção e recebe
o dataset real posteriormente. Para gerar modelos de planilha vazios, execute em api/:

```bash
python -m evaluation template --output ../evaluation/runs/template
```

## Coleta de dados em Markdown

A partir da raiz do repositório:

~~~bash
python -m pip install -r backend/crawler/requirements.txt
python -m backend.crawler.cnae
~~~

Veja [crawler/README.md](crawler/README.md) para a estrutura dos arquivos, validações e testes. A coleta inicial não exige banco de dados.

Para rodar as coletas e acompanhar o progresso numa página local, veja [Painel de coleta](crawler/README.md#painel-de-coleta).

Para coletar a LC 123/2006 e a CGSN 140/2018 em Markdown:

~~~bash
python -m backend.crawler.legislacao
~~~

Para baixar e extrair os anexos referenciados na coleta local da CGSN 140:

```bash
python -m backend.crawler.anexos
```

Para coletar os manuais de PGDAS-D/DEFIS, PGMEI e DASN-SIMEI e as perguntas e respostas do Simples e MEI:

```bash
python -m backend.crawler.manuais
```

Para coletar a documentação técnica e os pacotes XSD selecionados de NF-e/NFS-e:

```bash
python -m backend.crawler.documentos_fiscais
```

Para coletar o recorte inicial do cadastro CNPJ (leiaute, auxiliares e primeiras 100 empresas de porte 01/03 de um lote):

```bash
python -m backend.crawler.cnpj
```

Para coletar a agenda tributária federal publicada e orientações de PGDAS-D, DEFIS e DASN-SIMEI:

```bash
python -m backend.crawler.obrigacoes --periodo 2026-11
```

Para coletar a LGPD em Markdown a partir do texto atualizado oficial da Câmara:

```bash
python -m backend.crawler.legislacao --source lgpd
```

Para coletar as séries econômicas oficiais de meta Selic e IPCA no intervalo inicial:

```bash
python -m backend.crawler.economia --inicio 2025-01-01 --fim 2026-11-03
```

Para coletar as quatro normas contábeis simplificadas selecionadas do CFC:

```bash
python -m backend.crawler.contabilidade
```

Para coletar o recorte inicial da reforma tributária (EC 132, LC 214 e cronograma dos documentos fiscais):

```bash
python -m backend.crawler.reforma
```

Para coletar o Código Tributário Nacional em Markdown:

```bash
python -m backend.crawler.legislacao --source ctn
```

Para coletar a LC 116/2003 e sua lista de serviços do ISS:

```bash
python -m backend.crawler.legislacao --source lc116
```

## Refino da base

A camada [refino](refino/README.md) organiza documentos/versões/conteúdos, mantém proveniência e separa datasets. O perfil padrão cobre todos os regimes com foco DF. Consulte a [arquitetura](../docs/arquitetura/arquitetura-refino.md) e o [handoff para outros agentes](../handoff/refino/CONTINUAR.md). Originais preservados; PostgreSQL ainda não importado.

## Contas e sessões do MVP

O RAG agora exige sessão. Execute PostgreSQL e Redis e aplique a migração antes
de cadastrar contas:

```bash
docker compose -f backend/compose.yaml up -d postgres redis
docker compose -f backend/compose.yaml run --rm api alembic upgrade head
```

Faça rebuild da imagem após atualizar o código. Na execução nativa:
`python -m alembic -c backend/api/alembic.ini upgrade head`.

Obtenha `GET /auth/csrf`, preserve os cookies e envie `Origin` e
`X-CSRF-Token` nas requisições mutáveis, inclusive cadastro e login.
`POST /auth/register` e `/auth/login` recebem `email` e `password` (12–128
caracteres); cadastro cria sessão imediatamente. Após login/cadastro, obtenha
novamente o token CSRF, pois a sessão o rotaciona. `GET /auth/session` retorna
identidade; `POST /auth/logout` revoga a sessão. Cookies expiram em 24 horas.

HTTPS e `COOKIE_SECURE=true` são necessários fora do ambiente local.
`ALLOWED_ORIGINS` deve conter somente as origens confiáveis. O cadastro dispensa confirmação de e-mail.

### Recuperação de senha

Aplique a migração com `docker compose exec api alembic upgrade head` na pasta
`backend`. O Compose local captura os e-mails no Mailpit. Abra a tela de entrada,
solicite um link em **Esqueci minha senha** e consulte a [caixa local](http://localhost:8025).
O último link solicitado vale por 30 minutos. Redefinir a senha encerra as sessões da conta.

### Lembretes de vencimento

Ficam desligados até a pessoa ativar em **Tarefas e obrigações**. O `dispatcher` verifica a cada
dez minutos, das 8h às 20h de Brasília, e o `worker` envia no máximo um e-mail por conta e por dia,
com pendências que vencem em 7 dias, amanhã ou hoje. Como o cadastro não confirma o e-mail, a
mensagem leva só datas e quantidades. Os dois serviços precisam das variáveis `SMTP_*` e de
`FRONTEND_URL`; sem SMTP, nada é agendado.

A API executada fora do Compose pode usar a mesma caixa com `SMTP_HOST=127.0.0.1`,
`SMTP_PORT=1025`, `SMTP_STARTTLS=false` e `SMTP_FROM=acesso@sociodigital.test`.
Configure `FRONTEND_URL` com a URL do frontend usado para abrir o link (padrão
`http://localhost:3000`).

No Compose de produção, defina `FRONTEND_URL` com a URL HTTPS pública,
`SMTP_HOST`, `SMTP_PORT` e `SMTP_FROM` para um servidor com STARTTLS.
Com SMTP desativado, a API continua funcionando e o pedido de recuperação retorna HTTP 503.
Para autenticação, forneça `SMTP_USERNAME` e `SMTP_PASSWORD` pelo ambiente de deploy.

Os testes de acesso usam exclusivamente `sd_test` na porta 15432 e Redis DB 15
na porta 16379, em containers separados. Essa base é recriada por teste;
nunca aponte esse ambiente para dados da aplicação.

Para rodar os testes do MVP (`backend/api/tests/mvp`) localmente, suba os serviços
do perfil `test`, iguais aos do CI e sem volume: Postgres na 15432, Redis na 16379 e
S3 na 19000.

```bash
docker compose -f backend/compose.yaml --profile test up -d postgres-test redis-test storage-test
cd backend/api && .venv/Scripts/python -m pytest tests/mvp -q   # Linux/macOS: .venv/bin/python
docker compose -f backend/compose.yaml --profile test rm -sf postgres-test redis-test storage-test
```

Use `rm -sf` com os nomes dos serviços, e não `down`, que derruba o projeto inteiro (API, Qdrant e bancos).

## Leitura de guias no Assistente

Em `backend/.env` ou no ambiente do Compose, defina `GUIDE_VISION_ENABLED=true` e
`DEEPSEEK_API_KEY` com uma chave válida. Recrie a API e o worker com a configuração.
O modelo `deepseek-flash` recebe a imagem escolhida e a instrução de leitura.
`LLM_PROVIDER` continua definindo o provedor das consultas de texto.

Para homologar:

1. Na [tela Fiscal](http://localhost:3000/#fiscal?scope=obligations), abra o escopo
   **Obrigações**, adicione um documento do tipo **Guia** e anexe o
   [DAS fictício em PNG](../docs/media/das-ficticio.png).
2. No Assistente, abra **Conferir uma guia**, selecione a evidência e pergunte
   “Qual a competência e o valor desta guia?”.
3. Confira competência `10/2026`, vencimento `20/11/2026` e valor `R$ 81,05`.
   Abra a evidência pelo link da resposta. Pergunte sobre pagamento para conferir
   a indicação de que a situação permanece sem verificação oficial.
4. Envie também uma pergunta comum por texto. A interface de anexos aceita um PNG
   ou JPEG por mensagem, com até 10 MiB.

A imagem selecionada sai do bucket privado na chamada de leitura. Os campos
validados ficam no histórico da conversa e em uma etapa da execução. Os testes
automatizados simulam a resposta do provedor. Para checar a API com uma chave
válida isoladamente, rode em `backend/api`:

```bash
../../.venv/bin/python - <<'PYTEST'
from pathlib import Path
from app.assistant.agents.guide_vision import read_guide
from app.config import Settings

sample = Path("../../docs/media/das-ficticio.png").read_bytes()
reading, usage = read_guide(Settings(), sample, "image/png", timeout=45)
assert reading.model_dump(mode="json") == {
    "period": "2026-10", "due_date": "2026-11-20", "amount": "81.05",
}
print(usage["model"], usage["latency_ms"], "ms")
PYTEST
```

## Leitura de declarações DASN-SIMEI no Assistente

A declaração anual do MEI em PDF é lida no próprio servidor por um extrator
determinístico (`app/assistant/agents/declaration.py`), sem modelo de linguagem e sem
envio externo. Por isso funciona mesmo com `GUIDE_VISION_ENABLED=false`.

1. Na [tela Fiscal](http://localhost:3000/#fiscal?scope=obligations), adicione um
   documento do tipo **Declaração** e anexe
   `data/benchmark/multimodal/dasn_simei_excesso_92k.pdf`.
2. No Assistente, abra **Conferir um documento**, selecione a declaração e pergunte
   “O que diz esta declaração?” ou “Estourei o limite do MEI?”.
3. Confira no cartão **Dados lidos na declaração**: ano-calendário 2025, receita bruta de
   R$ 92.000,00, excesso de R$ 11.000,00 (13,58%) e desenquadramento a partir de 01/01/2026.

Os valores entram na etapa `document` e chegam ao agente fiscal como fonte
`evidence:<id>`, que ele cita sem refazer contas. O extrator foi feito para o layout
dos arquivos de `data/benchmark/multimodal/`; um PDF que ele não reconhece gera a
resposta “Não consegui ler a declaração…”.

## Jobs e armazenamento S3 local

O serviço `storage` usa SeaweedFS 4.53 (compatível com S3). A proposta inicial
MinIO foi substituída porque as imagens oficiais não estão disponíveis publicamente.
O contrato da aplicação continua usando boto3 e pode apontar para outro S3.

Depois das migrações, inicie `storage`, `worker` e `dispatcher`. Inicialize os buckets
privados uma vez com `ObjectStorage.initialize()`; a rotina administrativa de ingestão
será responsável por isso no fluxo seguinte. Originais jurídicos e anexos usam buckets
separados. URLs assinadas duram cinco minutos, e sua emissão deve ocorrer depois da
autorização do recurso.

`GET /operacoes/{id}` permite acompanhar somente operações da própria conta.
A operação no PostgreSQL é a outbox: o dispatcher encaminha apenas seu UUID ao RQ.
Após falha, até três tentativas são permitidas. Operações pendentes despachadas há mais
de quinze minutos podem ser reenfileiradas; handlers devem manter efeitos transacionais
no banco e usar chaves imutáveis/idempotentes para efeitos em S3 e Qdrant.

Referências de implementação: [sessões SQLAlchemy](https://docs.sqlalchemy.org/en/21/orm/session_basics.html),
[Argon2](https://argon2-cffi.readthedocs.io/en/stable/howto.html),
[RQ](https://python-rq.org/docs/),
[URLs S3 assinadas](https://docs.aws.amazon.com/boto3/latest/guide/s3-presigned-urls.html)
e [SeaweedFS S3](https://github.com/seaweedfs/seaweedfs/wiki/Amazon-S3-API).

## Ingestão administrativa de normas versionadas

Aplique as migrações e inicie storage, dispatcher e worker. Na pasta `backend/api`,
com as variáveis de ambiente configuradas:

```bash
python -m app.legal.cli ingest --file /caminho/norma.md --metadata /caminho/metadata.json --key lei123-v1
```

Metadados mínimos (exemplo de teste, não uma norma fiscal):

```json
{"document_key":"lei-teste","title":"Lei de teste","official_url":"https://example.org/lei","version_label":"v1","authority":"Teste","norm_type":"lei","jurisdiction":"BR","subjects":["MEI"]}
```

`effective_from` e `effective_to` são datas ISO opcionais. Vigência desconhecida
não equivale a vigência atual. O comando imprime o UUID da versão e agenda o job.
Recebe HTML, Markdown ou PDF textual até 20 MiB. PDFs sem texto exigem tratamento
manual. Original e JSON permanecem no bucket; o catálogo fica no PostgreSQL e os
vetores em `legal_versions_v1`, separada da coleção RAG existente.

O worker usa o embedding configurado, sem baixar modelos. Repetir chave e conteúdo
não duplica a operação. Alterar conteúdo ou metadados de uma versão existente gera
conflito; forneça nova identificação de versão. Publicação ocorre apenas após
normalização, escrita do JSON e indexação. Falhas após três tentativas marcam a
versão como falha. O comando idempotente com nova chave pode agendar uma recuperação.

## Biblioteca e leitor

Com sessão válida, `GET /normas` retorna catálogo paginado sem baixar documentos.
Filtros: `q`, `subject` (assunto exato), `norm_type`, `authority`, `effective_on`,
`limit` e `cursor`. A busca textual usa título, identificador e índice de termos
no PostgreSQL. Após atualizar instalações com versões já publicadas sem índice
textual, prepare reindexação administrativa antes de esperar busca pelo corpo;
a migração não baixa nem reprocessa objetos automaticamente.

`GET /normas/{document_id}/versoes/{version_id}` abre o leitor.
`GET /citacoes/resolver?document_id=...&version_id=...&anchor_id=...` resolve citações.
A resposta contém metadados, URLs temporárias e estado `exact`, `anchor_unavailable`
ou `version_unavailable`. Nunca substitui automaticamente uma versão histórica pela
atual. O CORS do bucket jurídico permite GET/HEAD somente para `ALLOWED_ORIGINS`.

## Conversas por empresa

`POST /empresas/{id}/conversas` cria uma conversa; GET na mesma rota lista as
conversas da empresa. `GET /conversas/{id}` recupera o cabeçalho e GET
`/conversas/{id}/mensagens` recupera o histórico. A empresa da conversa é fixa.

Envie `POST /conversas/{id}/mensagens` com `Idempotency-Key`, cookies e CSRF:
`{"text":"Como funciona o MEI?"}`. HTTP 202 retorna `operation_id`, `status_url`
e estado. Reenvio idêntico com a mesma chave recupera a operação; conteúdo diferente
retorna 409. Contexto ambíguo retorna `awaiting_data` com `missing_fields`.

Para confirmar a competência solicitada, envie uma nova chave idempotente e
`{"text":"Confirmo outubro de 2026","confirmation_for":"UUID_DA_OPERACAO","confirmation":{"period":"2026-10"}}`.
A confirmação retoma a operação original e preserva o perfil cadastrado. O histórico
mantém as mensagens de confirmação e o snapshot utilizado em cada solicitação.

## Respostas do assistente

O worker recupera trechos em `legal_versions_v1`, aplica limiar de similaridade e
vigência e confere novamente documento, versão publicada e âncora no catálogo.
A competência informada usa seu primeiro dia como referência de recuperação;
sem competência, usa a data atual. `reference_date` identifica essa escolha em
cada citação. Isso não define critérios de apuração do motor fiscal.

As respostas persistem citações estruturadas e até três próximos passos. Eles não
criam tarefas automaticamente. Sem contexto suficiente, o worker registra abstenção
sem chamar o gerador. Falha de geração ou citação inválida não publica resposta parcial.
Mensagens da mesma conversa aguardam processamento das anteriores; espera não
consome as três tentativas reservadas para falhas.

O formato enviado ao modelo usa gramática JSON simplificada para compatibilidade
com o servidor local; o backend valida integralmente os limites de resposta depois.
Para testar a geração real com documento sintético e índice em memória:

```bash
OLLAMA_TEST_URL=http://localhost:11434 .venv/bin/python -m pytest backend/api/tests/mvp/test_assistant.py::test_real_ollama_structured_response -q
```

Esse teste usa o PostgreSQL e Redis isolados dos demais testes MVP e não altera a
coleção Qdrant da aplicação. Não é uma avaliação de corretude tributária.

## Evidências, painel e tarefas

Cadastre obrigações manualmente em POST `/empresas/{id}/obrigacoes` com `name`,
`period` e `due_date` opcional. POST `/empresas/{id}/evidencias` recebe `kind`
(guide/payment/declaration/certificate/registration/other), `scope`
(registration/federal_certificate/obligations), competência, validade e vínculo de
obrigação opcionais. Use `Idempotency-Key`, sessão e CSRF. A origem é sempre declarada.

PUT `/evidencias/{id}/arquivo` recebe bytes PDF/PNG/JPEG até 10 MiB, com Content-Type.
Valida assinatura, tamanho e propriedade antes de registrar o anexo; não extrai
nem confirma o conteúdo. O anexo é imutável. GET na mesma rota emite URL temporária
somente após autorização. O arquivo permanece fora do índice jurídico.

GET `/empresas/{id}/situacao-fiscal` separa cadastro, certidão federal e obrigações,
mostrando ausência, declaração ou evidência vencida. Verificação oficial permanece
`unverified`, inclusive para pagamentos declarados. A cobertura é parcial.

POST/GET `/empresas/{id}/tarefas`, GET/PATCH `/tarefas/{id}` e GET do histórico
permitem organizar ações. PATCH recebe `completed` e chave idempotente; concluir ou
reabrir não altera situação fiscal. Para transformar um próximo passo em tarefa,
envie `source_message_id` e `source_step_index` (0–2) explicitamente. O backend
valida a empresa da mensagem e evita duplicar a tarefa do mesmo passo.
Listagens aceitam `limit` e `cursor`; tarefas também filtram por `completed`.

## Registro de regras fiscais

POST `/empresas/{id}/calculos` recebe `kind` (`mei`/`simples`) e `period` (`YYYY-MM`).
Valores monetários são strings decimais. O cálculo fica auditável em GET `/calculos/{id}`,
com regra, referências, entradas e snapshot da empresa. Sem regra revisada, retorna
`rule_unavailable` e nenhum valor calculado.

A administração ocorre por CLI, na pasta backend/api: `python -m app.fiscal.cli import --file regra.json`.
Importação sempre cria draft; não transforma tabelas legadas em regras aprovadas.
Uma revisão humana registrada usa `python -m app.fiscal.cli review --id UUID --reviewer NOME --evidence REFERENCIA_DA_REVISAO`.
Nenhuma regra tributária real revisada acompanha a aplicação. Testes usam parâmetros
sintéticos, que não devem ser usados para orientação ou apuração tributária.

Os simuladores usam Decimal, parâmetros explícitos e arredondamento HALF_UP registrado
na regra. O Fator R é comparado sem arredondamento prévio; alíquota efetiva usa a
precisão explícita da regra. Repartições preservam a soma em centavos, alocando resíduo
na maior participação (desempate pelo nome). Cenários especiais e RBT12 zero exigem
regra específica e retornam limitação, sem extrapolar faixas.

No chat, cálculos usam o campo estruturado `calculation` da mensagem, por exemplo:
`{"text":"Simular","calculation":{"kind":"mei","period":"2026-10","activity":"services","conditions_confirmed":true}}`.
O resultado é produzido e explicado deterministicamente, preserva o snapshot da
solicitação e não depende de o LLM fazer contas. Dados ausentes retornam `missing_inputs`;
casos fora da cobertura retornam `unsupported_case`. Nenhuma tabela sintética é seed
ou regra habilitada por padrão. Uma revisão identificada é condição para habilitar
parâmetros reais, e o mecanismo não certifica a qualificação do revisor.


## Escopo territorial e execução

Metadados de ingestão aceitam `jurisdiction: "BR"` para norma nacional ou `"BR-DF"`
(padrão BR-UF) para norma estadual/distrital. Escopo desconhecido permanece legível
na biblioteca, mas não é usado pelo assistente. A recuperação filtra o estado do
perfil e revalida escopo e vigência no catálogo. Normas municipais sem mapeamento
territorial ficam fora da recuperação automática nesta versão.

O reranker NVIDIA é opcional: habilite o profile `gpu` e configure `RERANKER_URL`
explicitamente para utilizá-lo. Com URL vazia, API e worker operam sem esse serviço.
Em execução nativa por HTTP, configure `COOKIE_SECURE=false` e origens permitidas;
as CLIs leem variáveis exportadas, sem carregar `.env` implicitamente.

Os testes de ponta a ponta são opt-in: `MVP_TEST_URL`, `MVP_DATABASE_URL` e
`MVP_S3_URL` devem apontar para uma stack **isolada de teste**. Eles criam somente
contas e documentos sintéticos. A avaliação fiscal profissional e o deploy público
não fazem parte dessa validação.


## Assistente multiagente

O worker executa um supervisor LLM, agente jurídico, diagnóstico fiscal e planejamento,
com etapas sequenciais e checkpoints no PostgreSQL. A API mantém o contrato HTTP 202;
`run_id` e `trace_id` identificam a execução. Consulte `status_url` para acompanhar etapas,
tentativas, modelo, versão de prompt e uso de tokens. O endpoint não expõe prompts ou leases.
Mensagens retornam `actions` estruturadas e preservam `next_steps` como textos.
Criar uma tarefa a partir de uma ação continua exigindo chamada explícita do usuário.

Antes de iniciar a nova versão, aplique as migrações:

```bash
docker compose --env-file backend/.env -f backend/compose.yaml run --rm api alembic upgrade head
docker compose --env-file backend/.env -f backend/compose.yaml up -d --build api worker dispatcher
```

Runs pendentes antigos são convertidos de forma idempotente no primeiro processamento.
Mensagens concluídas não são reprocessadas. Em caso de queda, o dispatcher recupera leases
expirados; etapas já concluídas não repetem inferência. Uma chamada LLM pode repetir se o
processo cair antes do checkpoint. Mensagens e cálculos têm identidades únicas no banco.

O estado `awaiting_data` indica campos retornados em `missing_fields`. Envie uma mensagem
com `confirmation_for` e `confirmation` contendo exatamente esses campos. Valores monetários
são strings decimais; confirmações nunca editam o perfil da empresa automaticamente.
São permitidas até duas confirmações, duas tentativas por etapa e dez minutos por rodada,
com uma execução ativa por empresa. As variáveis `AGENT_*` estão em `.env.example`.

Conectores oficiais permanecem fora desta entrega. Evidências são declaradas;
regras fiscais precisam de revisão humana. O texto de fatos fiscais e valores é montado
pelo servidor; a validação de IDs e âncoras não prova toda interpretação jurídica do modelo.

### Índice jurídico híbrido

A busca densa versionada continua disponível. Para preparar e ativar uma geração híbrida,
execute dentro do container da API, depois de publicar as normas desejadas:

```bash
python -m app.legal.cli build-hybrid
python -m app.legal.cli activate-hybrid --generation ID_RETORNADO
```

A geração usa coleção própria, preservando `legal_versions_v1` e `/rag/query`.
A ativação valida catálogo e cobertura. Mudanças no catálogo invalidam a seleção híbrida
até nova reconstrução; a recuperação usa a coleção densa e mantém filtros e âncoras.
Se configurado, o reranker existente reordena os trechos. Nenhum índice é reconstruído no startup.

### Verificação real opcional

Com os serviços isolados de teste (PostgreSQL 15432, Redis 16379 e Qdrant 16333):

```bash
MULTIAGENT_TEST_URL=http://localhost:11434 MULTIAGENT_QDRANT_URL=http://localhost:16333 \
  .venv/bin/python -m pytest backend/api/tests/mvp/test_multiagent_real.py -q -s
```

O teste usa norma demonstrativa e coleção temporária própria. Não publica regra fiscal real.

Contexto Qwen local: 8.192 tokens por padrão, com até 12.000 caracteres de texto recuperado. Para usar a janela ampliada do modelo local, configure explicitamente NUM_CTX=40960 e MAX_CONTEXT_CHARS=40960. O agente jurídico usa orçamento dinâmico para evidências, reservando saída, instruções, schema e metadados; o corte fixo de 2.200 caracteres foi removido. NUM_PREDICT continua 1.024. O limite de contexto não altera vigência nem reindexa documentos.

## Prompts e observabilidade no Langfuse

O Langfuse é a fonte dos prompts usados pelo RAG, pelo assistente e pelos experimentos.
A API e o worker usam o label `production`. Configure `LANGFUSE_BASE_URL`,
`LANGFUSE_PUBLIC_KEY` e `LANGFUSE_SECRET_KEY` com os dados do projeto em
`backend/.env` ou no gerenciador de segredos do ambiente. Use a URL da região
correspondente ou da instância própria.

Com essas variáveis exportadas no terminal e as dependências de
`backend/api/requirements.txt` instaladas, publique os prompts iniciais a partir da raiz:

```bash
python scripts/import_langfuse_prompts.py
docker compose --env-file backend/.env -f backend/compose.yaml up -d --build api worker
```

O importador usa `backend/api/prompt_catalog.json` para criar os prompts ausentes.
Pode ser executado novamente e preserva as versões já publicadas. Se um prompt
existir sem o label `production`, selecione a versão no painel antes de repetir a
importação. O catálogo também alimenta os testes offline e fica fora da imagem
de execução da aplicação.

Confira `/ready` para validar os prompts do RAG. Para verificar o assistente, faça
uma consulta com dados sintéticos e abra o trace `assistant.execute` no Langfuse.
As gerações mostram a versão do prompt principal e, em `prompt_versions`, as
versões dos componentes adicionais usados. Os traces registram etapas, modelo,
provedor, latência, contagens de tokens quando disponíveis e a categoria do erro.
O conteúdo de conversas, respostas, documentos e mensagens de exceção fica fora
dos traces.

O SDK mantém cache em memória. A API reutiliza o cache entre consultas e cada
processo de tarefa do RQ mantém seu próprio cache até terminar. Se o Langfuse
estiver indisponível quando um processo precisar buscar um prompt pela primeira
vez, o fluxo de IA afetado retorna um erro de dependência ou usa as tentativas já
configuradas no worker. Para reverter uma edição, mova o label `production` para a
versão anterior. Preserve as variáveis do template ao editar. Uma alteração em
`rag/embedding-query` também altera a entrada do modelo de embeddings e deve ser
validada com a avaliação de recuperação.

## Observabilidade com Grafana

O overlay `backend/compose.observability.yaml` acrescenta Prometheus, exportadores de Postgres e
Redis, um usuário só de leitura (`grafana_reader`) e o Grafana. É opcional: sem ele, a aplicação
sobe como antes. Antes de subir, preencha em `backend/.env` as variáveis `GRAFANA_ADMIN_PASSWORD`,
`GRAFANA_READER_PASSWORD` e `ALERT_EMAILS` (veja `.env.example`). No dev, os alertas chegam ao
Mailpit, em `localhost:8025`.

```bash
docker compose --env-file backend/.env -f backend/compose.yaml -f backend/compose.observability.yaml up -d
```

O `observability-init` cria o papel `grafana_reader` e concede só leitura no esquema
`observabilidade`, e roda a cada `up`. As views do esquema vêm da migração 0019: rode
`alembic upgrade head` antes de abrir os painéis.

- **Grafana:** `http://localhost:3001`, usuário `admin` e senha `GRAFANA_ADMIN_PASSWORD`. Não há
  cadastro nem acesso anônimo. Só escuta em `127.0.0.1`.
- **Painéis:** pasta "Sócio Digital", com Visão geral (a página inicial), Erros, Tempo de resposta,
  IA e Infraestrutura. Os arquivos em `backend/observabilidade/grafana/dashboards` são a fonte da
  verdade: mudanças feitas na tela não ficam.
- **Alertas:** sete regras em `backend/observabilidade/grafana/provisioning/alerting/regras.yaml`
  (Alerting, grupo "Sociodigital"). Avisam por e-mail ao disparar e ao normalizar, com repetição no
  máximo a cada 4 h. Os valores são propostas: ajuste depois de medir uma ou duas semanas.
- **Testar um alerta:** pare o worker com `docker compose --env-file backend/.env -f backend/compose.yaml
  -f backend/compose.observability.yaml stop worker`, espere cerca de 5 minutos e confira o e-mail
  "Worker parado" no Mailpit. Ao religar o worker (`start worker`), chega o e-mail de normalização.
- **Trocar a senha do `grafana_reader`:** edite `GRAFANA_READER_PASSWORD` em `backend/.env` e rode o
  mesmo `up -d` de novo. O `observability-init` reaplica a senha no banco e o Grafana recebe o novo
  valor do ambiente.
- **Métricas:** `/metrics` da API (porta 9100) e do dispatcher (9101) ficam só na rede interna do
  Docker. Pelo nginx, `/api/metrics` responde 404.

Na VM da Azure, o mesmo overlay entra com `OBSERVABILIDADE=true` em `backend/.env.prod`: veja
[docs/deploy-azure.md](../docs/deploy-azure.md).
