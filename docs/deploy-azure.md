# Deploy na Azure (VM com endereço fixo)

Este guia coloca o Sócio Digital numa VM Ubuntu da Azure com endereço fixo e HTTPS num domínio
próprio, por exemplo `https://app.socio-digital.com.br`. A VM roda o mesmo `compose.prod.yaml`, as
mesmas imagens do GHCR e o mesmo [script do deploy em Linux](deploy-linux.md).

Na frente fica a Cloudflare, no plano gratuito. Um container `cloudflared` na VM abre um túnel
nomeado de saída até ela, e a VM não abre nenhuma porta para a web. Quem tentar atacar o IP da VM
encontra tudo fechado. O tráfego do site passa pela Cloudflare, que serve o HTTPS, absorve ataques
de volume (DDoS) e aplica o WAF e o limite de requisições da [seção 4](#4-domínio-e-túnel-da-cloudflare).

Ele foi feito para o período de testes do grupo e para a banca da entrega. Depois disso,
[apague tudo](#apagar-tudo-depois-da-banca) para parar o gasto.

## Custo

A VM recomendada, `Standard_B2as_v2` com 2 vCPU e 8 GB, mais um disco de 64 GB e um IP fixo,
custa cerca de US$ 65 a 75 por mês em East US. O Brazil South custa por volta de 40% mais. Com o
crédito do Azure for Students, que vai de US$ 100 a 300, ela fica no ar de 1,5 a 4 meses. O
domínio custa à parte, cerca de R$ 40 por ano no Registro.br (`.com.br`) ou cerca de US$ 10 por
ano no Cloudflare Registrar (`.com`). O plano gratuito da Cloudflare não cobra nada.
Acompanhe o saldo no portal, em **Education > Overview**, e configure os alertas do
[passo 2](#2-criar-a-vm).

## 1. Azure CLI e login

Os comandos rodam no Ubuntu do WSL (veja o [deploy em Linux](deploy-linux.md)) ou em qualquer
Linux. Evite o Cloud Shell do portal: a chave SSH criada pelo `az vm create` ficaria nele, e não
no computador de onde você vai entrar na VM e copiar os segredos.

```bash
curl -sL https://aka.ms/InstallAzureCLIDeb | sudo bash
az login --use-device-code   # abra o link, digite o código e entre com a conta do Azure for Students
az account show --query "{assinatura:name, estado:state}" -o table
```

## 2. Criar a VM

Confira se a região e o tamanho são permitidos. O Azure for Students limita os dois. Se o
comando abaixo listar alguma restrição, troque a região (`-l`) ou use `Standard_B2ms`.

```bash
az vm list-skus -l eastus --size Standard_B2as_v2 -o table
```

Escolha um rótulo DNS único na região. Ele vira o endereço `<rótulo>.<região>.cloudapp.azure.com`.

```bash
REGIAO=eastus
ROTULO=socio-digital-g08
az group create -n rg-socio-digital -l "$REGIAO"
az vm create -g rg-socio-digital -n vm-socio-digital \
  --image Ubuntu2404 --size Standard_B2as_v2 \
  --admin-username lucas --generate-ssh-keys \
  --public-ip-sku Standard --public-ip-address-allocation static \
  --public-ip-address-dns-name "$ROTULO" \
  --os-disk-size-gb 64 --storage-sku StandardSSD_LRS
az vm show -d -g rg-socio-digital -n vm-socio-digital --query "{ip:publicIps, endereco:fqdns}" -o table
```

Fica aberta só a porta 22 (SSH, só com a chave criada em `~/.ssh`). Não abra a 80 nem a 443: o
site chega pelo túnel, e uma porta aberta deixaria contornar a Cloudflare pelo IP da VM. O rótulo
DNS serve só para o SSH. O banco, o Qdrant, o Redis, o armazenamento e a API ficam acessíveis
apenas dentro da VM.

**Alerta de gasto:** no portal, abra **Cost Management > Budgets** e crie um orçamento igual ao
crédito, com alertas por e-mail em 50% e 80%. Se a assinatura não oferecer orçamentos, confira o
saldo toda semana em **Education > Overview**.

## 3. Preparar a VM

Entre na VM com `ssh lucas@<rótulo>.<região>.cloudapp.azure.com` e instale o Docker. O
`cloudflared` roda num container, então não precisa instalá-lo.

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl git python3-venv
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" |
  sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo usermod -aG docker "$USER"
exit
```

Entre de novo, para o grupo `docker` passar a valer, e clone o repositório:

```bash
git clone https://github.com/SocioDigital-Official/RES-IA-Challenge-2.git
```

Até o merge do PR #60, o modo de endereço fixo só existe no branch dele: clone com
`git clone -b fix/assistente-pergunta-sem-especialista ...`.

## 4. Domínio e túnel da Cloudflare

Feito uma vez, no navegador. Os nomes dos menus são os do painel em dezembro de 2026.

1. **Domínio na Cloudflare.** Crie uma conta gratuita em `dash.cloudflare.com` e adicione o
   domínio no plano **Free**. Se comprou no Registro.br, troque lá os servidores DNS pelos dois
   que a Cloudflare indicar e espere o domínio aparecer como **Active**. No Cloudflare Registrar
   isso já vem feito.
2. **Túnel.** Em **Zero Trust > Networks > Tunnels**, crie um túnel do tipo **Cloudflared** com o
   nome `socio-digital`. Na tela de instalação, escolha **Docker** e copie só o token, o texto
   longo depois de `--token`. Ele vai para o `.env.prod` no passo 5. Não rode o comando mostrado:
   o compose sobe o `cloudflared`.
3. **Hostname público.** No mesmo túnel, em **Public Hostname**, adicione o subdomínio `app`, o
   seu domínio, o tipo **HTTP** e a URL `frontend:80`. O endereço final é
   `app.<seu-domínio>`, que vai no `DOMINIO_PUBLICO`.
4. **HTTPS.** Em **SSL/TLS > Edge Certificates**, ligue **Always Use HTTPS**.
5. **Limite de requisições na borda.** Em **Security > WAF > Rate limiting rules**, crie a regra
   que o plano Free permite:
   - **Se:** *URI Path* começa com `/api/`;
   - **Contagem:** por IP, 250 requisições em 10 s. Com outro período, ajuste na mesma proporção;
   - **Ação:** **Block** pelo tempo que o plano oferecer (10 s no Free).

   Ela barra o abuso antes de chegar à VM. O nginx da VM tem o próprio limite, um pouco abaixo
   (20 req/s com rajada de 60), para o caso de a regra mudar.

O WAF gerenciado gratuito e a proteção contra DDoS já vêm ligados. Durante um ataque em
andamento, ligue **Under Attack Mode** na visão geral do domínio. Ele desafia cada visitante antes
de liberar o site.

## 5. Segredos

Do computador que já tem o `.env.prod` preenchido (por exemplo, o Ubuntu do WSL), copie-o para a
VM junto com o login do DagsHub. Rode na raiz do clone:

```bash
cd ~/RES-IA-Challenge-2
VM=lucas@<rótulo>.<região>.cloudapp.azure.com
scp backend/.env.prod "$VM:RES-IA-Challenge-2/backend/.env.prod"
scp .dvc/config.local "$VM:RES-IA-Challenge-2/.dvc/config.local"
```

Na VM, informe o endereço e o token do túnel e proteja o arquivo. O token dá acesso ao túnel:
não o publique. Se vazar, gere outro no painel do túnel (**Refresh token**).

```bash
cd ~/RES-IA-Challenge-2
chmod 600 backend/.env.prod .dvc/config.local
sed -i '/^DOMINIO_PUBLICO=/d; /^CLOUDFLARE_TUNNEL_TOKEN=/d' backend/.env.prod
echo 'DOMINIO_PUBLICO=app.<seu-domínio>' >> backend/.env.prod
read -rsp 'Token do túnel: ' TOKEN && echo "CLOUDFLARE_TUNNEL_TOKEN=$TOKEN" >> backend/.env.prod; unset TOKEN; echo
```

Com `DOMINIO_PUBLICO` preenchido, o script grava `FRONTEND_URL`, `ALLOWED_ORIGINS` e
`S3_PUBLIC_ENDPOINT` com `https://<endereço>`.

## 6. Subir

```bash
bash scripts/deploy-linux.sh
```

No fim, ele imprime `Sócio Digital no ar: https://<endereço>`. No painel, o túnel passa a
aparecer como **Healthy**.

Se a VM reiniciar, a stack e o túnel voltam sozinhos, sem precisar rodar o script.

## Observabilidade (opcional)

Para acompanhar a stack (painéis e alertas por e-mail), ligue o overlay no `.env.prod` e rode o
script de novo:

```bash
cd ~/RES-IA-Challenge-2
sed -i '/^OBSERVABILIDADE=/d' backend/.env.prod
echo 'OBSERVABILIDADE=true' >> backend/.env.prod
```

Com a flag ligada, preencha também `GRAFANA_ADMIN_PASSWORD`, `GRAFANA_READER_PASSWORD` e
`ALERT_EMAILS` (senhas fortes, e-mails separados por vírgula). O script não sobe sem elas. Depois,
`bash scripts/deploy-linux.sh`. Nas atualizações pelo GitHub Actions a flag continua valendo, porque
o `deploy-remoto.sh` chama o mesmo script.

O Grafana fica só em `127.0.0.1:3001` na VM. Para abrir, faça um túnel SSH do seu computador:

```bash
ssh -L 3001:localhost:3001 <usuário>@<vm>
```

e acesse `http://localhost:3001` (usuário `admin`, senha `GRAFANA_ADMIN_PASSWORD`). Esta entrega
não tem hostname público para o Grafana: não crie um no túnel da Cloudflare nem abra a porta 3001
na VM. Para desligar, troque a linha por `OBSERVABILIDADE=false` e rode o script; os contêineres de
observabilidade saem na mesma subida.

## 7. Primeiro uso: dados

Faça uma vez, com a stack de pé:

```bash
python3 -m venv ~/.venv-deploy && ~/.venv-deploy/bin/pip install -q httpx dvc
~/.venv-deploy/bin/dvc pull data/qdrant/snapshots.dvc
~/.venv-deploy/bin/python scripts/qdrant_snapshot.py restaurar --qdrant http://localhost:6333
docker compose -f backend/compose.prod.yaml -f backend/compose.azure.yaml --env-file backend/.env.prod run --rm -v "$PWD/data/referencias:/ref:ro" api python -m app.legal.cli ingest --file /ref/lc123-art13.md --metadata /ref/lc123-art13.json --key lc123-art13-caput-2007-07
```

Saídas esperadas e limitações:

- O restore deve mostrar `knowledge_base_v2: 6975 pontos (esperado 6975) ok`.
- O snapshot é parcial e o catálogo tem só a LC 123 art. 13. Perguntas sobre outras normas recebem a recusa "Não encontrei contexto normativo…".

## 8. Deploy pelo GitHub Actions

Com isto configurado, o workflow **CD - Deploy Automatizado** entra na VM por SSH e faz o deploy
sozinho. O job roda `scripts/deploy-ssh.sh`, que atualiza o clone na `main` e chama o
`scripts/deploy-remoto.sh` na VM. Esse script faz três coisas:

1. Faz o backup do PostgreSQL em `~/backups-socio-digital`, mantendo os 7 mais recentes. Se o
   backup falhar, o deploy para antes de mexer em qualquer coisa.
2. Roda o mesmo `scripts/deploy-linux.sh` do deploy manual, com a tag de imagem pedida.
3. Confere em `/api/version` se a API no ar é o commit que acabou de ser publicado. Se não for, o
   job falha.

### Chave de deploy

Crie uma chave só para o Actions, sem senha, no seu computador (não na VM), e autorize-a na VM:

```bash
ssh-keygen -t ed25519 -N '' -C deploy-github-actions -f ~/.ssh/socio_digital_deploy
VM=lucas@<rótulo>.<região>.cloudapp.azure.com
ssh-copy-id -i ~/.ssh/socio_digital_deploy.pub "$VM"
ssh -i ~/.ssh/socio_digital_deploy "$VM" true && echo 'chave ok'
```

Pegue a impressão digital da VM para o Actions confiar só nela:

```bash
ssh-keyscan -t ed25519 <rótulo>.<região>.cloudapp.azure.com 2>/dev/null > known_hosts_vm
ssh-keygen -lf known_hosts_vm                              # no seu computador
ssh "$VM" ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub # na VM: o SHA256 tem de ser igual
```

### GitHub Environments

No repositório, abra **Settings > Environments**:

1. **production:** em **Deployment protection rules**, marque **Required reviewers** e escolha
   quem aprova. Cadastre os secrets e variables abaixo.
2. **staging:** sem secrets, o job de staging valida o compose e avisa que não há servidor, sem
   falhar. Se cadastrar nele os mesmos secrets da VM, cada merge na `main` vai para a VM
   automaticamente, sem aprovação.

| Tipo | Nome | Valor |
|---|---|---|
| Secret | `DEPLOY_HOST` | `<rótulo>.<região>.cloudapp.azure.com` |
| Secret | `DEPLOY_USER` | usuário da VM (ex.: `lucas`) |
| Secret | `DEPLOY_SSH_KEY` | conteúdo inteiro de `~/.ssh/socio_digital_deploy` (a chave privada) |
| Secret | `DEPLOY_KNOWN_HOSTS` | conteúdo de `known_hosts_vm` |
| Variable | `PUBLIC_URL` | `https://app.<seu-domínio>` (link mostrado no deploy) |
| Variable | `DEPLOY_DIR` | opcional; pasta do clone a partir do home (padrão `RES-IA-Challenge-2`) |

Depois de cadastrar a chave privada no GitHub, apague a cópia local se não for usá-la:
`rm ~/.ssh/socio_digital_deploy`. Para revogar o acesso do Actions, tire a linha
`deploy-github-actions` de `~/.ssh/authorized_keys` na VM.

As imagens do GHCR precisam ser públicas, como hoje. Se ficarem privadas, rode `docker login ghcr.io`
na VM uma vez, com um token que tenha só `read:packages`.

### Usar

| O que você quer | Como |
|---|---|
| Publicar a `main` atual na VM | **Actions > CD - Deploy Automatizado > Run workflow**: `production`, ação `deploy`, tag vazia. Aprove quando pedir. |
| Publicar uma versão | `git tag v1.2.0 && git push origin v1.2.0` e aprove o deploy de produção |
| Voltar para uma versão anterior | **Run workflow**: `production`, ação `rollback`, tag = SHA completo do commit estável ou `vX.Y.Z` |

O rollback troca só as imagens; o clone na VM continua na `main`. Se a versão com defeito aplicou
uma migração, veja a reversão de esquema em
[deploy-cd-e-rollback.md](arquitetura/deploy-cd-e-rollback.md).

Para restaurar um backup do banco num ambiente novo, com a stack de pé e o banco vazio:

```bash
gunzip -c ~/backups-socio-digital/<arquivo>.sql.gz |
  docker compose -f backend/compose.prod.yaml --env-file backend/.env.prod exec -T postgres psql -U postgres -d socio_digital
```

## Atualizar

Pelo GitHub Actions, como na [seção 8](#8-deploy-pelo-github-actions). À mão, na VM:

```bash
cd ~/RES-IA-Challenge-2 && git pull && IMAGE_TAG=<sha-do-commit> bash scripts/deploy-remoto.sh
```

O script faz o backup do banco, baixa as imagens novas e recria só o que mudou. Os dados ficam.
Sem `IMAGE_TAG`, use `bash scripts/deploy-linux.sh`, que sobe a tag do `.env.prod` (padrão
`latest`, a última da `main`).

## Parar e religar

| O que você quer | Comando |
|---|---|
| Parar a stack sem desligar a VM | `bash scripts/deploy-linux.sh --parar` (na VM) |
| Desligar a VM e parar a cobrança dela (disco e IP continuam cobrando, pouco) | `az vm deallocate -g rg-socio-digital -n vm-socio-digital` |
| Religar a VM; a stack volta sozinha | `az vm start -g rg-socio-digital -n vm-socio-digital` |
| Desligar todo dia às 3h de Brasília (6h UTC), se o crédito for curto | `az vm auto-shutdown -g rg-socio-digital -n vm-socio-digital --time 0600` |

## Apagar tudo depois da banca

```bash
az group delete -n rg-socio-digital --yes
```

O comando apaga a VM, o disco, o IP e os dados da VM, e o gasto para. O endereço deixa de existir.

## Problemas comuns

| Sintoma | Causa e saída |
|---|---|
| `DnsRecordInUse` ou rótulo já usado | Outro recurso na região usa o rótulo. Escolha outro em `ROTULO` e crie de novo. |
| `SkuNotAvailable`, `QuotaExceeded` ou `RequestDisallowedByPolicy` | A região ou o tamanho não são permitidos na assinatura. Troque `REGIAO` ou use `Standard_B2ms`. |
| Túnel **Down** ou erro 1033 no navegador | O `cloudflared` não conectou. Veja `docker logs socio-digital-prod-cloudflared-1`. Com token inválido, copie de novo o token do painel para o `.env.prod` e rode o script. |
| Erro 502 (*Bad gateway*) no navegador | O hostname público não aponta para `frontend:80`, ou o frontend ainda está subindo. Confira em **Public Hostname** e espere a stack ficar de pé. |
| `Sem permissão no Docker` | Saia e entre de novo pelo SSH, para o grupo `docker` passar a valer. |
| Pouca memória (containers reiniciando) | Veja `free -h`. Se faltar memória, passe para 16 GB com `az vm resize -g rg-socio-digital -n vm-socio-digital --size Standard_B4as_v2` (custa o dobro). |

## Riscos

- **Quem tiver o endereço pode criar conta.** Cada pergunta gasta crédito da DeepSeek. Mantenha
  pouco crédito na DeepSeek. O limite de IA é de 20 perguntas por minuto por sessão, 100 por dia
  por conta e 2.000 por dia somando todas as contas (cerca de US$ 6). Ajuste em
  `RATE_LIMIT_AI_PER_DAY` e `RATE_LIMIT_AI_GLOBAL_PER_DAY` no `.env.prod`.
- **Proteção de borda depende da conta da Cloudflare.** Quem entrar nela pode desligar o WAF ou
  apontar o domínio para outro lugar. Ligue a verificação em duas etapas na conta.
- **Só dados fictícios.** As perguntas, o contexto da empresa e as imagens da guia vão para a
  DeepSeek.
- **O endereço é público e indexável.** Não publique credenciais nem dados reais no sistema.
