# Deploy em Linux (WSL) — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Subir a stack de produção e publicá-la pelo túnel gratuito da Cloudflare a partir de um Linux (Ubuntu no WSL agora, VM da Azure depois), com um comando.

**Architecture:** Port do `scripts/deploy-pc.ps1` para bash, com as mesmas funções puras testáveis por `source` e o mesmo fluxo. Um guia de instalação do zero que serve ao WSL e à Azure. Tudo entra no PR #59 (`feat/deploy-pc-tunel`).

**Tech Stack:** bash, Docker Engine + plugin compose, `cloudflared`, Ubuntu LTS no WSL 2.6.

**Spec:** `docs/superpowers/specs/2026-12-03-deploy-linux-wsl-design.md`

## Global Constraints

- Só o frontend (`http://localhost:3000`) passa pelo túnel; nenhum segredo versionado nem impresso.
- O script não depende de WSL: nada de `/mnt/...`, `.exe` ou Docker Desktop.
- Mensagens em português, iguais às do `deploy-pc.ps1` onde o caso é o mesmo.
- `.sh` com fim de linha LF no repositório e no checkout do Windows.
- `deploy-pc.ps1` e `deploy-pc.tests.ps1` não mudam.

## Review Focus

- `.env.prod` com valor contendo `/`, `"`, `[`, `&`: `set_env_value` grava literal (teste na Task 1).
- PID salvo reaproveitado por outro processo: `stop_tunnel` não o mata (teste na Task 1).
- Log do `cloudflared` só com `api.trycloudflare.com` (erro de limite): sem endereço, mensagem do limite (teste na Task 1 para `tunnel_url`).
- Script rodado de fora da raiz do repositório: caminhos relativos ao próprio script (verificado na Task 3, rodando de `~`).
- Docker parado ou ausente: mensagem clara antes de abrir o túnel (verificado na Task 3).

---

### Task 1: Funções puras do `deploy-linux.sh` com auto-teste

**Files:**
- Create: `.gitattributes`
- Create: `scripts/deploy-linux.sh`
- Create: `scripts/deploy-linux.tests.sh`

**Interfaces:**
- Produces (em `scripts/deploy-linux.sh`, carregáveis por `source` sem executar `main`):
  - `tunnel_url` — lê o texto do log no stdin; imprime o endereço ou nada. Regex `https://[a-z0-9]+(-[a-z0-9]+)+\.trycloudflare\.com`, primeira ocorrência.
  - `set_env_value ARQUIVO CHAVE VALOR` — troca a linha `CHAVE=...` ou acrescenta no fim; demais linhas intactas; valor literal (via `awk` com `ENVIRON`, sem interpretar `&`, `\` ou `/`).
  - `stop_tunnel ARQUIVO_PID` — se o arquivo existe e `ps -p PID -o comm=` é `cloudflared`, `kill`; apaga o arquivo; sem arquivo, não falha.
  - Guarda: `[[ "${BASH_SOURCE[0]}" == "$0" ]] && main "$@"`.

- [ ] **Step 1:** `.gitattributes` com `*.sh text eol=lf`.
- [ ] **Step 2: Teste que falha.** `scripts/deploy-linux.tests.sh` (`set -euo pipefail`, `source` do script, função `check COND MSG` que imprime `FALHOU: MSG` e sai 1; fim imprime `ok`), com os mesmos casos do `deploy-pc.tests.ps1`:
  - `tunnel_url` acha `https://brave-otter-12ab.trycloudflare.com` no log de exemplo; devolve `https://x-y.trycloudflare.com` (sem barra) e ignora `https://api.trycloudflare.com/`; nada para `ERR failed to request quick Tunnel`.
  - `set_env_value` duas vezes em `FRONTEND_URL` → uma linha só com o valor novo; `ALLOWED_ORIGINS=["https://novo.trycloudflare.com","http://localhost:3000"]` acrescentado literal; `X=a&b/c\d` gravado literal; `A=1` e `B=2` preservados.
  - `stop_tunnel` com o PID de um `sleep 30` não o mata e apaga o arquivo; segunda chamada sem arquivo não falha.
- [ ] **Step 3:** `bash scripts/deploy-linux.tests.sh` → falha (`deploy-linux.sh` não existe).
- [ ] **Step 4:** Implementar as três funções e a guarda em `scripts/deploy-linux.sh` (`#!/usr/bin/env bash`, `set -euo pipefail`; cabeçalho com uso e link para `docs/deploy-linux.md`); `main` ainda vazio.
- [ ] **Step 5:** `bash scripts/deploy-linux.tests.sh` → `ok` (no Git Bash do Windows agora; no Ubuntu na Task 3).
- [ ] **Step 6:** Commit `feat(deploy): funções do deploy em Linux (túnel, .env.prod, PID)`.

### Task 2: Fluxo do script e guia

**Files:**
- Modify: `scripts/deploy-linux.sh` (função `main`)
- Create: `docs/deploy-linux.md`
- Modify: `docs/deploy-pc.md` (seção "Próximo passo: Azure" aponta para o guia Linux)

**Interfaces:**
- Consumes: `tunnel_url`, `set_env_value`, `stop_tunnel` (Task 1).
- Produces: `scripts/deploy-linux.sh [--parar]`.

- [ ] **Step 1: `main`**, na ordem do `deploy-pc.ps1`:
  1. raiz = pai do diretório do script; `ENV_PROD=$raiz/backend/.env.prod`; `prod=(docker compose -f "$raiz/backend/compose.prod.yaml" --env-file "$ENV_PROD")`; estado em `${XDG_STATE_HOME:-$HOME/.local/state}/socio-digital-tunel/` (`cloudflared.log`, `cloudflared.pid`).
  2. `docker` e `cloudflared` no PATH; `docker info` ok, senão `O Docker não está rodando. Inicie-o (sudo systemctl start docker) e tente de novo.`; `.env.prod` existe; `POSTGRES_PASSWORD`, `S3_ACCESS_KEY`, `S3_SECRET_KEY`, `DEEPSEEK_API_KEY` não vazios (`grep -q "^$k=[^[:space:]]"`).
  3. `stop_tunnel`; com `--parar`: `"${prod[@]}" stop`, imprime `Túnel e stack de produção parados.` e sai.
  4. `nohup cloudflared tunnel --no-autoupdate --url http://localhost:3000 >"$log" 2>&1 &`, salva `$!`, espera até 60 s por `tunnel_url <"$log"`, encerrando cedo se o processo morrer; sem endereço: mata, mostra `tail -n 20` do log e sai com a mensagem do limite de túneis do script do Windows.
  5. `set_env_value` para `FRONTEND_URL`, `ALLOWED_ORIGINS` (`["<url>","http://localhost:3000"]`) e `S3_PUBLIC_ENDPOINT`; `IMAGE_TAG=latest` se ausente.
  6. `pull`, `up -d --wait --wait-timeout 900`; `http://localhost:3000/api/ready` obrigatório (10 tentativas, 3 s); imprime `Sócio Digital no ar: <url>` e o aviso de mandar só ao grupo; público com 20 tentativas, falha só como aviso de DNS.
- [ ] **Step 2: `docs/deploy-linux.md`**: pré-requisitos; **no WSL** (`wsl --install -d Ubuntu-24.04`, usuário do Linux, desligar a integração do Docker Desktop para o Ubuntu e parar o Docker Desktop); **no Ubuntu/Azure** (Docker Engine pelo repositório apt oficial, usuário no grupo `docker`, `cloudflared` pelo repositório apt da Cloudflare, `git clone` em `~`); `.env.prod` (mesma tabela do `deploy-pc.md`); subir, primeiro uso (snapshot: copiar `data/qdrant/snapshots` ou `dvc pull`; `pip`/venv para `qdrant_snapshot.py`; ingestão da LC 123), parar, problemas comuns, diferenças na Azure (VM sem WSL; mesmos passos a partir do Ubuntu).
- [ ] **Step 3:** `bash -n scripts/deploy-linux.sh` e `bash scripts/deploy-linux.tests.sh` → `ok`; `shellcheck` se disponível no Ubuntu (Task 3).
- [ ] **Step 4:** Commit `feat(deploy): sobe a stack de produção em Linux atrás do Cloudflare Tunnel` e `docs(deploy): guia do deploy em Linux (WSL e Azure)`.

### Task 3: Ensaio real no WSL

Seguir `docs/deploy-linux.md` ao pé da letra; todo passo que precisar mudar no guia, corrigir no guia.

- [ ] **Step 1:** Parar a stack do Docker Desktop (`deploy-pc.ps1 -Parar`) e fechar o Docker Desktop.
- [ ] **Step 2:** Instalar o Ubuntu (Lucas cria usuário e senha), Docker Engine e `cloudflared`; `docker run --rm hello-world` ok.
- [ ] **Step 3:** Clonar o repositório no `~`, `git checkout feat/deploy-pc-tunel`, copiar `backend/.env.prod` do clone do Windows sem imprimir, `bash scripts/deploy-linux.tests.sh` → `ok`.
- [ ] **Step 4:** Com o Docker parado, rodar o script de `~` → mensagem do Docker. Docker de pé: rodar → `Sócio Digital no ar: <url>`. Se o `frontend:latest` do GHCR ainda for o antigo, montar `frontend` localmente e `up -d --no-deps frontend`.
- [ ] **Step 5:** Primeiro uso: snapshot restaurado (`knowledge_base_v2: 6975 pontos ... ok`) e LC 123 ingerida.
- [ ] **Step 6:** Pelo link público (DNS externo): `/api/ready` 200; cadastro 201; pergunta da LC 123 responde com `[1]`; Leitor (`json_url`) 200; `--parar` derruba túnel e stack.
- [ ] **Step 7:** Commit das correções do guia; push; atualizar a descrição do PR #59.
