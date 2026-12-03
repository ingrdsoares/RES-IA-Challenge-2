# Deploy de teste em Linux (WSL), ensaio da Azure — design curto

**Data:** 03/12/2026 · **Tamanho:** mudança pequena (um script bash, seu auto-teste e um guia)
· **Base:** [2026-12-03-deploy-pc-tunel-design.md](2026-12-03-deploy-pc-tunel-design.md)

## Intenção

Rodar a stack de produção e publicá-la pelo túnel gratuito da Cloudflare a partir de um Linux,
para preparar a Azure. O WSL do PC do Lucas serve de ensaio, e o mesmo roteiro (instalação,
script e primeiro uso) deve valer sem mudança numa VM Linux da Azure.

## Objetivos

- `scripts/deploy-linux.sh` faz o que o `deploy-pc.ps1` faz: confere pré-requisitos, abre o
  túnel, grava `FRONTEND_URL`, `ALLOWED_ORIGINS` e `S3_PUBLIC_ENDPOINT` no `.env.prod`, roda
  `pull` + `up --wait`, confere `/ready`, e com `--parar` derruba o túnel e a stack.
- `docs/deploy-linux.md` com a instalação do zero: Ubuntu no WSL, Docker Engine, `cloudflared`,
  clone do repositório no Linux, `.env.prod` e primeiro uso (snapshot + norma).
- Ensaio feito de verdade no WSL: a stack sobe, o link público abre e o Assistente responde.

## Fora do escopo

- Ambiente de desenvolvimento no WSL: `rodar-localmente.ps1` continua no Windows.
- Criar a VM na Azure, domínio próprio, serviço que sobe sozinho com o sistema.
- Remover o `deploy-pc.ps1`: ele fica para quem usa só o Windows.

## Anti-objetivos

- Script que só funciona no WSL (caminho `/mnt/...`, `.exe` do Windows, Docker Desktop).
- Expor outra porta além do frontend pelo túnel; versionar segredos.

## Restrições encontradas

- O WSL tem só a distro interna do Docker Desktop: é preciso instalar o Ubuntu (o Lucas cria
  usuário e senha do Linux na primeira abertura).
- O Docker Desktop injeta o próprio `docker` no Ubuntu quando a integração com o WSL está ligada.
  Para ensaiar a Azure, ela fica desligada para o Ubuntu e o Docker Engine é instalado nele. As
  portas são as mesmas da stack do Windows: o Docker Desktop fica parado durante o ensaio.
- As imagens do GHCR são públicas (pull sem login).
- Os dados começam vazios: o snapshot do DVC é copiado do clone do Windows (`/mnt/e/...`) só no
  ensaio; na Azure, `dvc pull`.
- O `frontend:latest` do GHCR só tem o nginx novo depois do merge do PR #59.

## Abordagens

| Abordagem | Troca | Decisão |
|---|---|---|
| Ubuntu no WSL com Docker Engine próprio | Igual à VM da Azure; baixa as imagens de novo e começa sem dados | **Escolhida** |
| Ubuntu no WSL usando o Docker Desktop | Menos instalação, aproveita dados; não ensaia o Docker da Azure | Descartada |
| PowerShell no Linux (`pwsh`) com o script atual | Nada novo para escrever, mas `pwsh` não é padrão numa VM | Descartada |

## Design

- `scripts/deploy-linux.sh` (bash, `set -euo pipefail`), funções testáveis por `source`:
  `tunnel_url` (extrai o endereço do log), `set_env_value` (troca ou acrescenta `CHAVE=valor`),
  `stop_tunnel` (só encerra o PID salvo se o processo for `cloudflared`). `cloudflared` sobe com
  `nohup` e log em `${XDG_STATE_HOME:-~/.local/state}/socio-digital-tunel/`. Mesmas mensagens de
  erro do script do Windows (limite de túneis, `/ready` local obrigatório, público só aviso).
- `scripts/deploy-linux.tests.sh`: asserts simples, sem framework, iguais aos do PowerShell.
- Entra no próprio PR #59 (`feat/deploy-pc-tunel`), que ainda não será fechado: precisa do nginx
  novo e do `.gitignore` com `.env.prod`. **Aprovado por:** Lucas, na conversa.

## Deixado para quem implementar

- Versão do Ubuntu (a LTS mais recente oferecida pelo `wsl --install`) e como instalar o
  `cloudflared` (repositório apt da Cloudflare).
- Testar a stack antes do merge do #59 montando o `frontend` localmente no Ubuntu.
