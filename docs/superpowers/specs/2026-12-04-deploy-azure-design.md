# Deploy na Azure (VM Ubuntu com endereço fixo) — design curto

**Data:** 04/12/2026 · **Tamanho:** mudança pequena (overlay do compose, modo de endereço fixo no
script, guia) mais a criação da VM · **Base:** [2026-12-03-deploy-linux-wsl-design.md](2026-12-03-deploy-linux-wsl-design.md)

## Intenção

Deixar o Sócio Digital no ar na Azure, com endereço fixo e HTTPS, para os colegas testarem por
algumas semanas e para a banca da entrega até a data dela. Depois da banca, a VM é apagada.

## Objetivos

- Um endereço que não muda, com HTTPS, que pode constar no material da entrega.
- A stack fica ligada durante o período de testes, sem depender do PC do Lucas.
- O roteiro do ensaio no WSL vale na VM: mesmo `compose.prod.yaml`, mesmas imagens, mesmo script.
- Gasto dentro do crédito do Azure for Students (US$ 100 a 300), com alerta antes de acabar.

## Fora do escopo

- Usuários reais, alta disponibilidade, escala, backup além do disco da VM.
- Carregar mais normas no catálogo ou a base completa: continua uma norma (LC 123 art. 13) e o
  snapshot parcial, como no teste no PC.
- Deploy automático pelo CD (os jobs de staging/produção seguem simulados); atualizar é rodar o
  script na VM.
- Domínio próprio.

## Anti-objetivos

- Expor Postgres, Redis, Qdrant, S3 ou a API direto: só 80/443 (Caddy) e 22 (SSH só com chave).
- Segredos no Git ou impressos.
- Gasto que estoure o crédito sem aviso.

## Restrições encontradas

- O Azure for Students costuma limitar regiões e vCPUs; a região e o tamanho saem do que a conta permitir.
- Embeddings em CPU + Postgres + Qdrant + Redis + SeaweedFS pedem cerca de 8 GB de RAM.
- `restart: always` no compose: depois de religar a VM, a stack volta sozinha; com endereço fixo e
  sem túnel, isso passa a ser vantagem.
- `COOKIE_SECURE=true` exige HTTPS; o CSRF exige o endereço em `ALLOWED_ORIGINS`.
- O nginx do frontend repassa `Host` ao storage para a assinatura SigV4 conferir: o proxy na frente
  precisa preservar o `Host` (o Caddy preserva por padrão).
- `dvc pull` do DagsHub exige login (`.dvc/config.local`).

## Abordagens

| Abordagem | Troca | Decisão |
|---|---|---|
| VM Ubuntu + compose + Caddy com HTTPS automático + nome gratuito da Azure (`<nome>.<região>.cloudapp.azure.com`) | Endereço fixo sem comprar domínio; abre 80/443 | **Escolhida** (Lucas) |
| VM + túnel da Cloudflare com nome próprio | Nenhuma porta aberta; exige comprar domínio | Descartada |
| Serviços gerenciados (Container Apps, Postgres, Storage) | Mais caro para o crédito; troca S3 por Blob; foge do ensaio | Descartada |
| VM + túnel com link aleatório | Link muda a cada reinício: ruim para a banca | Descartada |

## Design

- **`backend/compose.azure.yaml`** (overlay sobre o `compose.prod.yaml`): serviço `caddy`
  (imagem oficial) nas portas 80 e 443, `reverse_proxy frontend:80`, domínio vindo de
  `DOMINIO_PUBLICO`, volumes para os certificados. O frontend continua só em `127.0.0.1:3000`.
- **`scripts/deploy-linux.sh`**: com `DOMINIO_PUBLICO` preenchido no `.env.prod`, não abre túnel;
  grava `FRONTEND_URL`, `ALLOWED_ORIGINS` e `S3_PUBLIC_ENDPOINT` com `https://<domínio>` e sobe
  com os dois arquivos de compose. Sem a variável, segue como hoje (túnel). `--parar` vale nos dois.
- **VM** (decisões minhas, ajustáveis ao que a conta permitir):
  - região mais barata entre as permitidas (provavelmente East US);
  - `Standard_B2as_v2` (2 vCPU, 8 GB), ou `Standard_B2ms` se não houver;
  - Ubuntu 24.04, disco Standard SSD de 64 GB;
  - IP público estático com rótulo DNS (`socio-digital`);
  - portas 80/443 abertas e 22 só com chave SSH.
- **Custos:** orçamento na assinatura com alertas por e-mail em 50% e 80% do crédito. Sem
  desligamento automático (os colegas usam a qualquer hora); o guia mostra como ligá-lo se o
  crédito for o de US$ 100.
- **Criação pela Azure CLI** (`az`), com os comandos no guia, para ser repetível e para eu poder
  executar depois do `az login` do Lucas.
- **`docs/deploy-azure.md`**:
  - criar a VM;
  - instalar pelo passo 2 do `deploy-linux.md`;
  - copiar o `.env.prod` por `scp`;
  - preencher `DOMINIO_PUBLICO`;
  - subir;
  - primeiro uso (DVC com login + LC 123);
  - atualizar;
  - custos;
  - apagar tudo depois da banca (`az group delete`).

## Deixado para quem implementar

- Versão da imagem do Caddy e se o `/api/ready` público entra como verificação final do script no
  modo fixo (sim, como no túnel).
- Se o frontend antigo do GHCR ainda estiver valendo (PR #60 sem merge), montar a imagem na VM como
  no ensaio.
