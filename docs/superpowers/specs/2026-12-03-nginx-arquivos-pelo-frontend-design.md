# Arquivos do S3 pelo mesmo endereço do frontend — design curto

**Data:** 03/12/2026 · **Tamanho:** mudança pequena · **Aprovado por:** Lucas, na conversa

## Intenção

No deploy pelo túnel ([2026-12-03-deploy-pc-tunel-design.md](2026-12-03-deploy-pc-tunel-design.md)),
os links assinados do S3 apontam para `http://localhost:9000`. Quem acessa de fora não abre o
trecho da norma no Leitor nem baixa anexos. Os arquivos devem sair pelo mesmo endereço do frontend,
sem expor o S3 em outra porta. Isso também é pré-requisito para a Azure, que terá domínio fixo.

## Abordagens

| Abordagem | Troca | Decisão |
|---|---|---|
| nginx do frontend encaminha `/legal/` e `/private/` (buckets, path-style) para `storage:8333`, mantendo caminho e `Host` | Pequena; a assinatura SigV4 confere porque o host assinado é o que chega ao S3 | **Escolhida** |
| Segundo túnel só para o S3 | Expõe o armazenamento (anti-objetivo do deploy) | Descartada |
| API serve os arquivos | Mais código na API e no frontend | Descartada |

## Design

- `frontend/nginx.conf`:
  - `resolver 127.0.0.11 valid=10s` e upstreams em variáveis: o nginx reconsulta o DNS do Docker, o
    que corrige o 502 depois que a API é recriada e deixa o nginx subir mesmo sem `storage`;
  - `location ~ ^/(legal|private)/` → `storage:8333` com o URI original e `Host $http_host`.
- `scripts/deploy-pc.ps1`: grava `S3_PUBLIC_ENDPOINT=<link do túnel>` e deixa de reiniciar o
  frontend. Essa remoção vale a partir da imagem do frontend publicada com este nginx: ela entra no
  mesmo merge.
- Desenvolvimento: `S3_PUBLIC_ENDPOINT=http://localhost:9000` não muda; as rotas novas ficam sem uso.

## Verificação

Imagem do frontend montada localmente e usada na stack de produção. Pelo link público, com DNS
externo: um link assinado da norma (`json_url`) e um anexo baixam com 200. Um link com a assinatura
adulterada dá 403. A API recriada não gera 502 sem reiniciar o frontend. O nginx sobe sem `storage`.
