# Deploy de teste no PC com Cloudflare Tunnel — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** um comando no PC Windows sobe a stack de produção (imagens do GHCR) e a publica por um túnel gratuito da Cloudflare, imprimindo o link para os colegas.

**Architecture:** `scripts/deploy-pc.ps1` (PowerShell 5.1) inicia `cloudflared tunnel --url http://localhost:3000`, lê o endereço `*.trycloudflare.com` do log, grava `FRONTEND_URL`/`ALLOWED_ORIGINS` em `backend/.env.prod` e roda `docker compose -f backend/compose.prod.yaml --env-file backend/.env.prod pull` + `up -d --wait`. As duas funções puras (achar o endereço no log, gravar chave no `.env`) ficam no mesmo arquivo e têm um auto-teste em `scripts/deploy-pc.tests.ps1`. Dados do primeiro uso e o passo a passo ficam em `docs/deploy-pc.md`.

**Tech Stack:** PowerShell 5.1, Docker Compose, cloudflared 2026.8.3 (já instalado), `scripts/qdrant_snapshot.py`, `app.legal.cli`.

**Spec:** `docs/superpowers/specs/2026-12-03-deploy-pc-tunel-design.md`

## Global Constraints

- Só o frontend (`http://localhost:3000`) passa pelo túnel; nenhuma outra porta é exposta e nada é aberto no roteador.
- Compose: `backend/compose.prod.yaml` com `--env-file backend/.env.prod`; projeto `socio-digital-prod`.
- `backend/.env.prod` nunca é versionado (entra no `.gitignore` na Task 1).
- `IMAGE_TAG=latest` (tag que o CD publica a cada merge na `main`).
- `COOKIE_SECURE=true`; `ALLOWED_ORIGINS` = `["<endereço do túnel>","http://localhost:3000"]`; `FRONTEND_URL` = endereço do túnel, sem barra no fim.
- Stack de desenvolvimento é parada com `docker compose -f backend/compose.yaml stop` (nunca `down -v`): os dados de dev ficam.
- Sem mudança no código da aplicação.

## Review Focus

1. `cloudflared` não imprime endereço em 60 s (sem internet, já em uso) → o script para, mostra o fim do log e não mexe no `.env.prod` nem na stack. (Task 2, verificação manual 2c)
2. `backend/.env.prod` ausente ou com obrigatória vazia → mensagem dizendo para copiar o `.env.prod.example`, antes de abrir o túnel. (Task 2, verificação 2b)
3. Rodar o script duas vezes seguidas → o túnel antigo é encerrado antes do novo (sem dois `cloudflared` vivos) e as chaves do `.env.prod` são substituídas, não duplicadas. (Task 1 teste `Set-EnvValue substitui sem duplicar`; Task 2 verificação 2d)
4. Endereço gravado com barra final ou em outra forma → CSRF recusa todo POST (`Origin` não bate). (Task 1 teste `Get-TunnelUrl devolve sem barra`; Task 2 verificação 2a, cadastro pelo link público)
5. Stack de dev de pé ao rodar → conflito de portas. (Task 2: parada da dev antes do `up`)

---

### Task 1: Funções puras e auto-teste

**Files:**
- Create: `scripts/deploy-pc.ps1` (só as funções e a guarda de dot-source nesta task)
- Create: `scripts/deploy-pc.tests.ps1`
- Modify: `.gitignore` (adicionar `.env.prod` junto de `.env` na linha 47)

**Interfaces:**
- Produces:
  - `Get-TunnelUrl([string]$LogText) -> [string]` — primeiro `https://<subdominio>.trycloudflare.com` do texto, sem barra final; `$null` se não houver.
  - `Set-EnvValue([string]$Path, [string]$Key, [string]$Value) -> void` — substitui a linha `KEY=...` (âncora no início da linha) ou acrescenta no fim; preserva as demais linhas; grava UTF-8 sem BOM.
  - O corpo principal do script roda só quando não é dot-sourced: `if ($MyInvocation.InvocationName -ne '.') { Main }`.

- [ ] **Step 1: Escrever `scripts/deploy-pc.tests.ps1`** (asserts simples, sem Pester; sai com código 1 na primeira falha)

```powershell
. "$PSScriptRoot\deploy-pc.ps1"
function Assert($cond, $msg) { if (-not $cond) { Write-Host "FALHOU: $msg"; exit 1 } }

$log = "2026-12-03T12:00:00Z INF |  https://brave-otter-12ab.trycloudflare.com  |`n2026-12-03T12:00:01Z INF Registered tunnel connection"
Assert ((Get-TunnelUrl $log) -eq 'https://brave-otter-12ab.trycloudflare.com') 'Get-TunnelUrl acha o endereço'
Assert ((Get-TunnelUrl 'https://api.trycloudflare.com/ é o serviço; https://x-y.trycloudflare.com/') -eq 'https://x-y.trycloudflare.com') 'Get-TunnelUrl devolve sem barra e ignora api.'
Assert ($null -eq (Get-TunnelUrl 'ERR failed to request quick Tunnel')) 'Get-TunnelUrl sem endereço'

$f = New-TemporaryFile
Set-Content $f "A=1`nFRONTEND_URL=https://velho.trycloudflare.com`nB=2" -NoNewline
Set-EnvValue $f 'FRONTEND_URL' 'https://novo.trycloudflare.com'
Set-EnvValue $f 'FRONTEND_URL' 'https://novo.trycloudflare.com'
Set-EnvValue $f 'ALLOWED_ORIGINS' '["https://novo.trycloudflare.com","http://localhost:3000"]'
$linhas = Get-Content $f
Assert (($linhas | Where-Object { $_ -like 'FRONTEND_URL=*' }).Count -eq 1) 'Set-EnvValue substitui sem duplicar'
Assert ($linhas -contains 'FRONTEND_URL=https://novo.trycloudflare.com') 'valor novo gravado'
Assert ($linhas -contains 'ALLOWED_ORIGINS=["https://novo.trycloudflare.com","http://localhost:3000"]') 'chave nova acrescentada'
Assert ($linhas -contains 'A=1' -and $linhas -contains 'B=2') 'demais linhas preservadas'
Assert (-not ([IO.File]::ReadAllBytes($f)[0] -eq 0xEF)) 'sem BOM'
Remove-Item $f
Write-Host 'ok'
```

Nota: o subdomínio `api.trycloudflare.com` aparece em mensagens de erro do cloudflared; a regex deve exigir um subdomínio com hífen (`https://[a-z0-9]+(-[a-z0-9]+)+\.trycloudflare\.com`), que é o formato dos endereços gerados.

- [ ] **Step 2: Rodar e ver falhar**

Run: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/deploy-pc.tests.ps1`
Expected: erro "não é possível localizar deploy-pc.ps1" ou "Get-TunnelUrl não é reconhecido".

- [ ] **Step 3: Implementar `Get-TunnelUrl` e `Set-EnvValue` em `scripts/deploy-pc.ps1`**, com a guarda de dot-source e um `function Main {}` vazio por enquanto. Gravar com `[IO.File]::WriteAllLines($Path, $linhas, (New-Object Text.UTF8Encoding $false))`.

- [ ] **Step 4: Rodar e ver passar**

Run: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/deploy-pc.tests.ps1`
Expected: `ok`

- [ ] **Step 5: `.gitignore`** — adicionar `.env.prod`; conferir com `git check-ignore -v backend/.env.prod` (deve citar o `.gitignore`).

- [ ] **Step 6: Commit**

```bash
git add scripts/deploy-pc.ps1 scripts/deploy-pc.tests.ps1 .gitignore
git commit -m "feat(deploy): funções do deploy no PC (endereço do túnel e .env.prod)"
```

---

### Task 2: Subir e parar a stack com o túnel

**Files:**
- Modify: `scripts/deploy-pc.ps1` (`Main`, parâmetro `-Parar`)

**Interfaces:**
- Consumes: `Get-TunnelUrl`, `Set-EnvValue` (Task 1).
- Produces: `scripts/deploy-pc.ps1 [-Parar]`; arquivos de estado em `$env:TEMP\socio-digital-tunel\` (fora do repositório): `cloudflared.log`, `cloudflared.pid`.

Comportamento de `Main` (nesta ordem):
1. Raiz = pasta pai de `$PSScriptRoot`. Exigir `docker` e `cloudflared` no PATH; exigir `backend/.env.prod` com `POSTGRES_PASSWORD`, `S3_ACCESS_KEY`, `S3_SECRET_KEY` e `DEEPSEEK_API_KEY` não vazios — senão `throw "Copie backend/.env.prod.example para backend/.env.prod e preencha ..."` (nomear as que faltam).
2. Encerrar o `cloudflared` anterior pelo PID salvo, se vivo.
3. Com `-Parar`: `docker compose -f backend/compose.prod.yaml --env-file backend/.env.prod stop`, apagar o PID e sair.
4. `docker compose -f backend/compose.yaml stop` (sem erro se não estiver de pé).
5. `Start-Process cloudflared -ArgumentList 'tunnel','--no-autoupdate','--url','http://localhost:3000' -RedirectStandardError <log> -WindowStyle Hidden -PassThru`; salvar o PID.
6. Ler o log a cada 1 s por até 60 s com `Get-TunnelUrl`; se não vier, matar o processo, mostrar as últimas 20 linhas do log e `throw`.
7. `Set-EnvValue` em `FRONTEND_URL` (endereço) e `ALLOWED_ORIGINS` (`["<endereço>","http://localhost:3000"]`); `IMAGE_TAG` = `latest` se a chave não existir.
8. `docker compose ... pull` e `docker compose ... up -d --wait --wait-timeout 900` (embeddings baixa o modelo na primeira vez).
9. `Invoke-WebRequest "<endereço>/api/ready" -UseBasicParsing` com até 10 tentativas de 3 s (o DNS do túnel leva alguns segundos); imprimir em destaque `Sócio Digital no ar: <endereço>`.

- [ ] **Step 1: Implementar `Main` e `-Parar` conforme acima.**

- [ ] **Step 2: Rodar o auto-teste da Task 1 de novo** (a guarda de dot-source não pode disparar `Main`)

Run: `powershell -NoProfile -ExecutionPolicy Bypass -File scripts/deploy-pc.tests.ps1`
Expected: `ok`

- [ ] **Step 3: Verificações manuais** (precisa de `backend/.env.prod` preenchido; peça ao Lucas para criá-lo a partir do `.env.prod.example` — não leia nem imprima a chave)
  - **2a** `powershell -ExecutionPolicy Bypass -File scripts/deploy-pc.ps1` → imprime o link; `curl -s <link>/api/ready` devolve `{"status":"ready"}`; pelo link, `POST /api/auth/register` com `Origin: <link>` e o CSRF de `/api/auth/csrf` devolve 201 (prova que `ALLOWED_ORIGINS` e o cookie seguro funcionam).
  - **2b** renomear temporariamente `backend/.env.prod` → o script para com a mensagem do passo 1, sem abrir túnel (`Get-Process cloudflared` vazio).
  - **2c** com a rede desligada (ou `--url` apontando para porta inválida não serve; desligar o Wi-Fi/cabo) → após 60 s, erro com o fim do log; `.env.prod` sem alteração (`git diff --no-index` contra cópia prévia ou comparar hash).
  - **2d** rodar o script duas vezes → só um `cloudflared` vivo; `.env.prod` com uma linha `FRONTEND_URL`, igual ao novo link.
  - **2e** `scripts/deploy-pc.ps1 -Parar` → nenhum `cloudflared`; `docker compose -p socio-digital-prod ps` sem serviços rodando.

- [ ] **Step 4: Commit**

```bash
git add scripts/deploy-pc.ps1
git commit -m "feat(deploy): sobe a stack de produção no PC atrás do Cloudflare Tunnel"
```

---

### Task 3: Dados do primeiro uso e guia

**Files:**
- Create: `docs/deploy-pc.md`
- Modify: `README.md` (uma linha em "Rode localmente" apontando para `docs/deploy-pc.md`)

Conteúdo do guia (curto, para quem roda o PC):
1. Pré-requisitos: Docker Desktop, `cloudflared` (`winget install Cloudflare.cloudflared`), Python com `httpx` (para o snapshot).
2. `copy backend\.env.prod.example backend\.env.prod` e o que preencher: as quatro obrigatórias, `GUIDE_VISION_ENABLED=true`, as chaves do Langfuse com `LANGFUSE_BASE_URL` do projeto, `ADMIN_EMAILS`. `FRONTEND_URL`/`ALLOWED_ORIGINS` o script preenche.
3. Primeiro uso, com a stack de produção de pé:
   - snapshot: os arquivos já estão em `data/qdrant/snapshots/`; se não, `pip install dvc` e `dvc pull data/qdrant/snapshots.dvc`. Depois `python scripts/qdrant_snapshot.py restaurar --qdrant http://localhost:6333` (base parcial: 6.975 trechos).
   - catálogo do Assistente: `docker compose -f backend/compose.prod.yaml --env-file backend/.env.prod run --rm -v "${PWD}/data/referencias:/ref:ro" api python -m app.legal.cli ingest --file /ref/lc123-art13.md --metadata /ref/lc123-art13.json --key lc123-art13-caput-2007-07`.
4. Dia a dia: subir, mandar o link, parar; o link muda a cada subida; atualizar = rodar de novo.
5. Riscos: link aberto a quem o tiver (crédito da DeepSeek pré-pago, carregar pouco), só dados fictícios, PC precisa ficar ligado e sem suspender.
6. Próximo passo (Azure): o mesmo `compose.prod.yaml` numa VM com Docker; túnel com domínio próprio + Cloudflare Access, ou o ingress da própria Azure.

- [ ] **Step 1: Escrever `docs/deploy-pc.md` e a linha no `README.md`.**

- [ ] **Step 2: Executar o primeiro uso seguindo o guia ao pé da letra** e conferir:
  - `restaurar` imprime `knowledge_base_v2: 6975 pontos (esperado 6975) ok`;
  - pelo link público, criar conta, cadastrar empresa e perguntar “Qual a periodicidade do recolhimento pelo documento único de arrecadação no Simples Nacional?” → resposta com `[1]` da LC 123/2006 (mesmo resultado da entrega de 01/12).
  Corrigir o guia onde ele divergir do que foi preciso fazer.

- [ ] **Step 3: Commit**

```bash
git add docs/deploy-pc.md README.md
git commit -m "docs(deploy): guia do deploy de teste no PC com Cloudflare Tunnel"
```
