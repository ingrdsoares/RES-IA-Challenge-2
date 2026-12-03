# Deploy de teste no PC (Cloudflare Tunnel)

Coloca o Sócio Digital no ar a partir de um PC Windows para o grupo testar pela internet.
Roda a stack de produção (`backend/compose.prod.yaml`) com as imagens que o CD publica no GHCR,
as mesmas que irão para a Azure, e a publica por um túnel gratuito da Cloudflare. Nenhuma porta
do roteador é aberta e só o frontend passa pelo túnel.

O modelo de linguagem é a API da DeepSeek (`deepseek-chat`; a leitura da guia em imagem usa
`deepseek-flash`). O único modelo que roda no PC é o de embeddings (Qwen3-Embedding-0.6B, em CPU),
que transforma a pergunta em vetor para a busca: a DeepSeek não oferece API de embeddings.

Design: [`docs/superpowers/specs/2026-12-03-deploy-pc-tunel-design.md`](superpowers/specs/2026-12-03-deploy-pc-tunel-design.md).

## Pré-requisitos

- Docker Desktop aberto.
- `cloudflared`: `winget install Cloudflare.cloudflared` (abra um terminal novo depois).
- Python com `httpx` (`pip install httpx`), só para restaurar o snapshot no primeiro uso.
- Crédito na DeepSeek (pré-pago) e as chaves do projeto no Langfuse com os prompts importados.

## Configurar (uma vez)

```powershell
copy backend\.env.prod.example backend\.env.prod
```

Preencha em `backend\.env.prod` (o arquivo está no `.gitignore`; nunca o versione):

| Variável | Valor |
|---|---|
| `POSTGRES_PASSWORD`, `S3_SECRET_KEY` | senhas fortes novas (`python -c "import secrets;print(secrets.token_urlsafe(32))"`) |
| `S3_ACCESS_KEY` | um nome qualquer, ex.: `sdprod` |
| `DEEPSEEK_API_KEY` | chave da DeepSeek |
| `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY`, `LANGFUSE_BASE_URL` | do projeto no Langfuse (a região, ex.: `https://us.cloud.langfuse.com`) |
| `GUIDE_VISION_ENABLED` | `true` para ler a guia DAS em imagem |
| `S3_PUBLIC_ENDPOINT` | `http://localhost:9000` |
| `IMAGE_TAG` | `latest` (última versão da `main`) |

`FRONTEND_URL` e `ALLOWED_ORIGINS` o script preenche a cada subida. Sem SMTP, só a recuperação
de senha fica indisponível.

## Subir

```powershell
powershell -ExecutionPolicy Bypass -File scripts\deploy-pc.ps1
```

O script para a stack de desenvolvimento (as portas são as mesmas; os dados dela ficam), abre o
túnel, grava o endereço no `.env.prod`, baixa as imagens, sobe tudo e confere o `/ready`. No fim:

```
Sócio Digital no ar: https://<palavras-aleatorias>.trycloudflare.com
```

A primeira subida baixa as imagens e o modelo de embeddings (~1,2 GB) e leva alguns minutos; as
seguintes, cerca de 1 minuto. Para atualizar para a versão mais nova da `main`, rode o mesmo comando.

## Primeiro uso: dados

Com a stack de pé, uma vez:

1. Base do `/rag/query` (snapshot do DVC, **parcial**: 6.975 de 153.001 trechos). Os arquivos já
   estão em `data/qdrant/snapshots/`; se não estiverem, `pip install dvc` e
   `dvc pull data/qdrant/snapshots.dvc`.

   ```powershell
   python scripts\qdrant_snapshot.py restaurar --qdrant http://localhost:6333
   ```

   Esperado: `knowledge_base_v2: 6975 pontos (esperado 6975) ok`.

2. Catálogo de normas do Assistente (o excerto de referência da LC 123/2006):

   ```powershell
   docker compose -f backend\compose.prod.yaml --env-file backend\.env.prod run --rm -v "${PWD}\data\referencias:/ref:ro" api python -m app.legal.cli ingest --file /ref/lc123-art13.md --metadata /ref/lc123-art13.json --key lc123-art13-caput-2007-07
   ```

   O worker publica a norma em alguns segundos. Teste: crie uma conta pelo link, cadastre uma
   empresa e pergunte "Qual a periodicidade do recolhimento pelo documento único de arrecadação no
   Simples Nacional?". A resposta cita `[1] LC 123/2006 — art. 13`.

Com uma norma só no catálogo, perguntas sobre outras regras recebem a recusa "Não encontrei
contexto normativo…". A leitura da guia e da DASN, a Situação fiscal e as tarefas funcionam normalmente.

## Parar

```powershell
powershell -ExecutionPolicy Bypass -File scripts\deploy-pc.ps1 -Parar
```

Derruba o túnel e para a stack de produção (os dados ficam nos volumes `socio-digital-prod_*`).
Para voltar ao desenvolvimento: `docker compose -f backend\compose.yaml up -d`.

## Problemas comuns

| Sintoma | Causa e saída |
|---|---|
| `O Docker não está rodando` | Abra o Docker Desktop e espere ele ficar pronto. |
| `failed to parse quick Tunnel ID` | A Cloudflare limita túneis gratuitos seguidos. Espere alguns minutos e rode de novo. |
| Aviso amarelo: o link ainda não respondeu daqui | O DNS da sua rede ainda não conhece o endereço novo (aconteceu na rede da UnB). Em outra rede, ou depois de alguns minutos, abre. |
| Link fora do ar depois de um tempo | O PC suspendeu, reiniciou ou o `cloudflared` caiu. Rode o script de novo: o link muda. |
| `/api` com erro 502 | O nginx guardou o IP antigo da API. O script já reinicia o frontend; à mão: `docker restart socio-digital-prod-frontend-1`. |

## Limitação conhecida: Leitor e anexos só abrem no PC do deploy

O texto da norma no Leitor (ao clicar numa citação `[n]`) e o download de guias e declarações
vêm de links assinados do armazenamento S3, montados com `S3_PUBLIC_ENDPOINT=http://localhost:9000`.
Na máquina de um colega, `localhost:9000` é o próprio PC dele, então esses links não abrem. A
resposta, a lista de fontes citadas, a leitura da guia e da DASN e o resto do app funcionam.

A correção fica fora deste teste porque muda a aplicação: servir o armazenamento pelo mesmo
endereço do frontend (um `location` no `frontend/nginx.conf` encaminhando para `storage:8333`,
com `S3_PUBLIC_ENDPOINT` apontando para ele). Na Azure, com domínio fixo, isso já precisa estar resolvido.

## Riscos deste teste

- **Quem tiver o link entra e pode criar conta.** Cada pergunta gasta crédito da DeepSeek. Mande o
  link só para o grupo e mantenha pouco crédito na conta (o rate limit de IA é 20/min por sessão).
- **Só dados fictícios.** As perguntas, o contexto da empresa e as imagens de guia vão para a DeepSeek.
- **O PC precisa ficar ligado e sem suspender** enquanto o grupo testa. Túneis gratuitos não têm garantia de disponibilidade.

## Próximo passo: Azure

O que roda aqui é o mesmo `compose.prod.yaml` com as imagens do GHCR. Na Azure, o caminho mais
curto é uma VM Linux com Docker rodando o mesmo compose. Para o endereço público, há duas saídas:
um túnel da Cloudflare com domínio próprio e Cloudflare Access (lista de e-mails autorizados), ou
o ingress da própria Azure com HTTPS. Em qualquer um, troque `FRONTEND_URL`/`ALLOWED_ORIGINS` pelo
domínio fixo e deixe de rodar este script.
