# Deploy na Azure — plano de implementação

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Colocar o Sócio Digital numa VM Ubuntu da Azure com endereço fixo e HTTPS, usando o mesmo compose, as mesmas imagens e o mesmo script do ensaio no WSL.

**Architecture:** Overlay `backend/compose.azure.yaml` acrescenta um Caddy (80/443, HTTPS automático) na frente do frontend. O `scripts/deploy-linux.sh` ganha um modo de endereço fixo, acionado por `DOMINIO_PUBLICO` no `.env.prod`, que pula o túnel e sobe com os dois arquivos de compose. A VM é criada pela Azure CLI, com os comandos em `docs/deploy-azure.md`. Tudo entra no PR #60 (`fix/assistente-pergunta-sem-especialista`).

**Tech Stack:** bash, Docker Compose, Caddy 2, Azure CLI (`az`), Ubuntu 24.04.

**Spec:** `docs/superpowers/specs/2026-12-04-deploy-azure-design.md`

## Global Constraints

- Portas públicas na VM: só 80, 443 e 22 (SSH só com chave). Postgres, Redis, Qdrant, S3 e a API não ficam expostos.
- Nenhum segredo no Git ou impresso (`.env.prod`, `.dvc/config.local`, chaves SSH).
- Sem `DOMINIO_PUBLICO`, o `deploy-linux.sh` se comporta como hoje (túnel), e os testes atuais continuam passando.
- O proxy na frente preserva o `Host` (assinatura SigV4 dos links do S3).
- Criar a VM gasta crédito: só depois da confirmação explícita do Lucas.
- VM: região mais barata permitida (provavelmente `eastus`), `Standard_B2as_v2` (ou `Standard_B2ms`), Ubuntu 24.04, disco Standard SSD 64 GB, IP estático com rótulo DNS.

## Review Focus

- `DOMINIO_PUBLICO` com `https://` ou barra no fim: o script normaliza para o host puro (teste na Task 2).
- Modo fixo sem `cloudflared` instalado na VM: não pode exigir nem chamar o `cloudflared` (teste na Task 2).
- `--parar` no modo fixo derruba também o Caddy (usa os dois arquivos de compose) (teste na Task 2).
- VM reiniciada: a stack e o HTTPS voltam sozinhos, sem rodar o script (verificado na Task 4).
- Rótulo DNS já usado por outra pessoa na região: o guia usa um nome com sufixo do grupo e diz o que fazer se falhar (Task 3).

---

### Task 1: Caddy na frente do frontend

**Files:**
- Create: `backend/compose.azure.yaml`
- Create: `backend/caddy/Caddyfile`

**Interfaces:**
- Produces: serviço `caddy` (portas `80:80` e `443:443`), volumes `caddy_data` e `caddy_config`; exige `DOMINIO_PUBLICO` (`${DOMINIO_PUBLICO:?...}`); `Caddyfile` com `{$DOMINIO_PUBLICO} { reverse_proxy frontend:80 }`.

- [ ] **Step 1:** Criar os dois arquivos. Imagem `caddy:2-alpine`; `depends_on: [frontend]`; `restart: always`; Caddyfile montado só leitura.
- [ ] **Step 2:** `DOMINIO_PUBLICO=exemplo.cloudapp.azure.com docker compose -f backend/compose.prod.yaml -f backend/compose.azure.yaml --env-file backend/.env.prod.example config -q` → sem erro; sem a variável → erro com a mensagem do `:?`.
- [ ] **Step 3:** `docker run --rm -e DOMINIO_PUBLICO=exemplo.cloudapp.azure.com -v "$PWD/backend/caddy/Caddyfile:/etc/caddy/Caddyfile:ro" caddy:2-alpine caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile` → `Valid configuration` (no Ubuntu do WSL).
- [ ] **Step 4:** Commit `feat(deploy): Caddy com HTTPS na frente do frontend para a Azure`.

### Task 2: Modo de endereço fixo no `deploy-linux.sh`

**Files:**
- Modify: `scripts/deploy-linux.sh`
- Modify: `scripts/deploy-linux.tests.sh`

**Interfaces:**
- Consumes: `set_env_value`, `stop_tunnel`, `tunnel_url` (já existentes); `backend/compose.azure.yaml` (Task 1).
- Produces: `env_value ARQUIVO CHAVE` — imprime o valor da linha `CHAVE=...` (vazio se ausente). Modo fixo quando `env_value "$env_prod" DOMINIO_PUBLICO` não é vazio.

- [ ] **Step 1: Testes que falham** em `scripts/deploy-linux.tests.sh`:
  - `env_value` devolve `x/y=z` para `K=x/y=z` e vazio para chave ausente.
  - Com a cópia do script do teste de `--parar` (`.env.prod` falso + `DOMINIO_PUBLICO=https://socio-digital-g08.eastus.cloudapp.azure.com/`, `docker` e `cloudflared` falsos que registram as chamadas, `curl` falso ok): a subida grava `FRONTEND_URL=https://socio-digital-g08.eastus.cloudapp.azure.com`, `S3_PUBLIC_ENDPOINT` igual e `ALLOWED_ORIGINS=["https://socio-digital-g08.eastus.cloudapp.azure.com","http://localhost:3000"]`; o `up` do docker inclui `compose.azure.yaml`; o `cloudflared` nunca é chamado; e o script passa mesmo sem `cloudflared` no PATH.
  - `--parar` no modo fixo chama `down` com `compose.azure.yaml`.
- [ ] **Step 2:** `bash scripts/deploy-linux.tests.sh` → `FALHOU: ...` (modo fixo inexistente).
- [ ] **Step 3:** Implementar:
  - `env_value`;
  - normalizar `DOMINIO_PUBLICO`, tirando `https://`, `http://` e a barra final;
  - no modo fixo, acrescentar `-f compose.azure.yaml` ao `prod`, exigir só `docker` e `curl`, pular o túnel e usar `url=https://<host>`;
  - fora do modo fixo, nada muda;
  - mensagem final `Sócio Digital no ar: <url>`, sem o aviso de "link muda a cada subida" no modo fixo.
- [ ] **Step 4:** `bash scripts/deploy-linux.tests.sh` → `ok` (Git Bash e Ubuntu do WSL).
- [ ] **Step 5:** Commit `feat(deploy): modo de endereço fixo no deploy em Linux`.

### Task 3: Guia da Azure

**Files:**
- Create: `docs/deploy-azure.md`
- Modify: `docs/deploy-linux.md` (seção "Riscos e próximo passo" aponta para o guia da Azure)

- [ ] **Step 1:** Escrever o guia com:
  - **Azure CLI no Ubuntu do WSL:** `curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash` e `az login --use-device-code`.
  - **Região e tamanho permitidos:** `az vm list-skus -l eastus --size Standard_B2as_v2 -o table`, sem restrição.
  - **Grupo de recursos e VM:** `az group create -n rg-socio-digital -l eastus`, depois `az vm create` com:
    - `-g rg-socio-digital -n vm-socio-digital --image Ubuntu2404 --size Standard_B2as_v2`;
    - `--admin-username lucas --generate-ssh-keys`;
    - `--public-ip-sku Standard --public-ip-address-allocation static --public-ip-address-dns-name socio-digital-g08`;
    - `--os-disk-size-gb 64 --storage-sku StandardSSD_LRS`.
  - **Portas:** `az vm open-port -g rg-socio-digital -n vm-socio-digital --port 80,443 --priority 1010`.
  - **Orçamento com alertas de 50% e 80%:** `az consumption budget create`; se a assinatura recusar, fazer pelo portal em Cost Management.
  - **Na VM, por `ssh`:**
    - passo 2 do `deploy-linux.md`, sem o `cloudflared`;
    - clonar;
    - `scp` do `.env.prod` e do `.dvc/config.local`;
    - `DOMINIO_PUBLICO=<rótulo>.<região>.cloudapp.azure.com`;
    - `bash scripts/deploy-linux.sh`;
    - primeiro uso (DVC + LC 123).
  - **Atualizar:** `git pull` e o script de novo.
  - **Desligamento automático opcional:** `az vm auto-shutdown`.
  - **Apagar tudo depois da banca:** `az group delete -n rg-socio-digital`.
  - **Problemas comuns:** rótulo DNS em uso; região ou tamanho não permitidos; certificado não emitido com a porta 80 fechada.
- [ ] **Step 2:** Commit `docs(deploy): guia do deploy na Azure`.

### Task 4: VM real na Azure

Seguir `docs/deploy-azure.md` ao pé da letra, corrigindo no guia o que precisar mudar. Antes do
merge do PR #60, clonar o branch dele (`-b fix/assistente-pergunta-sem-especialista`) e montar o
`frontend` localmente na VM, como no ensaio do WSL: o `frontend:latest` do GHCR ainda é o antigo.

- [ ] **Step 1:** Azure CLI no Ubuntu do WSL; Lucas faz o `az login --use-device-code`; `az account show` mostra a assinatura Azure for Students.
- [ ] **Step 2:** Conferir região e tamanho permitidos e o crédito disponível; **pedir confirmação ao Lucas** com região, tamanho e custo estimado por mês.
- [ ] **Step 3:** Criar o grupo de recursos, a VM, as portas e o orçamento. `az vm show -d` → IP e FQDN.
- [ ] **Step 4:** Na VM: instalar, clonar, copiar segredos sem imprimir, preencher `DOMINIO_PUBLICO`, rodar o script → `Sócio Digital no ar: https://<fqdn>`. Se o frontend do GHCR ainda for o antigo (PR #60 sem merge), montar o `frontend` na VM e rodar `up -d --no-deps frontend`.
- [ ] **Step 5:** Primeiro uso: snapshot (`knowledge_base_v2: 6975 pontos ... ok`) e LC 123 ingerida.
- [ ] **Step 6:** Do PC:
  - `https://<fqdn>/api/ready` → 200, com certificado válido (sem `-k`);
  - `http://` redireciona para `https://`;
  - `e2e_tunel.py` → cadastro 201 e resposta com `[1]`;
  - `e2e_arquivos.py` → Leitor 200, assinatura adulterada 403;
  - "O que você pode fazer?" → respondida, se a imagem da API tiver a correção.
- [ ] **Step 7:** `az vm restart` → `/api/ready` 200 de novo sem rodar o script.
- [ ] **Step 8:** Portas 5432, 6333, 6379, 8000, 9000 e 3000 fechadas por fora (`curl --max-time 5` falha).
- [ ] **Step 9:** Commit das correções do guia, push, atualizar a descrição do PR #60 (sem citar o Windows) e a memória com o FQDN e os dados da VM.
