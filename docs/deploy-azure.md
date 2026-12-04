# Deploy na Azure (VM com endereço fixo)

Este guia coloca o Sócio Digital numa VM Ubuntu da Azure com endereço fixo e HTTPS, por exemplo
`https://socio-digital-g08.eastus.cloudapp.azure.com`. A VM roda o mesmo `compose.prod.yaml`, as
mesmas imagens do GHCR e o mesmo [script do deploy em Linux](deploy-linux.md). Na frente, um
Caddy pega o certificado HTTPS sozinho. Não há túnel, e o endereço não muda.

Ele foi feito para o período de testes do grupo e para a banca da entrega. Depois disso,
[apague tudo](#apagar-tudo-depois-da-banca) para parar o gasto.

## Custo

A VM recomendada, `Standard_B2as_v2` com 2 vCPU e 8 GB, mais um disco de 64 GB e um IP fixo,
custa cerca de US$ 65 a 75 por mês em East US. O Brazil South custa por volta de 40% mais. Com o
crédito do Azure for Students, que vai de US$ 100 a 300, ela fica no ar de 1,5 a 4 meses.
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
az vm open-port -g rg-socio-digital -n vm-socio-digital --port 80,443 --priority 1010
az vm show -d -g rg-socio-digital -n vm-socio-digital --query "{ip:publicIps, endereco:fqdns}" -o table
```

Ficam abertas só as portas 22 (SSH, só com a chave criada em `~/.ssh`), 80 e 443. O banco, o
Qdrant, o Redis, o armazenamento e a API ficam acessíveis apenas dentro da VM.

**Alerta de gasto:** no portal, abra **Cost Management > Budgets** e crie um orçamento igual ao
crédito, com alertas por e-mail em 50% e 80%. Se a assinatura não oferecer orçamentos, confira o
saldo toda semana em **Education > Overview**.

## 3. Preparar a VM

Entre na VM com `ssh lucas@<rótulo>.<região>.cloudapp.azure.com` e instale o Docker. Esta VM não
usa o `cloudflared`.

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
git clone https://github.com/ingrdsoares/RES-IA-Challenge-2.git
```

Até o merge do PR #60, o modo de endereço fixo só existe no branch dele: clone com
`git clone -b fix/assistente-pergunta-sem-especialista ...`.

## 4. Segredos

Do computador que já tem o `.env.prod` preenchido (por exemplo, o Ubuntu do WSL), copie-o para a
VM junto com o login do DagsHub. Rode na raiz do clone:

```bash
cd ~/RES-IA-Challenge-2
VM=lucas@<rótulo>.<região>.cloudapp.azure.com
scp backend/.env.prod "$VM:RES-IA-Challenge-2/backend/.env.prod"
scp .dvc/config.local "$VM:RES-IA-Challenge-2/.dvc/config.local"
```

Na VM, informe o endereço fixo e proteja o arquivo:

```bash
cd ~/RES-IA-Challenge-2
chmod 600 backend/.env.prod .dvc/config.local
sed -i 's/^DOMINIO_PUBLICO=.*/DOMINIO_PUBLICO=<rótulo>.<região>.cloudapp.azure.com/' backend/.env.prod
grep '^DOMINIO_PUBLICO=' backend/.env.prod || echo 'DOMINIO_PUBLICO=<rótulo>.<região>.cloudapp.azure.com' >> backend/.env.prod
```

Com `DOMINIO_PUBLICO` preenchido, o script grava `FRONTEND_URL`, `ALLOWED_ORIGINS` e
`S3_PUBLIC_ENDPOINT` com `https://<endereço>`.

## 5. Subir

```bash
bash scripts/deploy-linux.sh
```

No fim, ele imprime `Sócio Digital no ar: https://<endereço>`. Na primeira subida, o Caddy leva
alguns minutos para emitir o certificado.

Se a VM reiniciar, a stack e o HTTPS voltam sozinhos, sem precisar rodar o script.

## 6. Primeiro uso: dados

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

## Atualizar

Quando sair uma versão nova na `main`:

```bash
cd ~/RES-IA-Challenge-2 && git pull && bash scripts/deploy-linux.sh
```

O script baixa as imagens novas e recria só o que mudou. Os dados ficam.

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
| HTTPS não abre depois de alguns minutos | O Let's Encrypt precisa da porta 80 aberta. Confira o `az vm open-port` e veja `docker logs socio-digital-prod-caddy-1`. |
| `Sem permissão no Docker` | Saia e entre de novo pelo SSH, para o grupo `docker` passar a valer. |
| Pouca memória (containers reiniciando) | Veja `free -h`. Se faltar memória, passe para 16 GB com `az vm resize -g rg-socio-digital -n vm-socio-digital --size Standard_B4as_v2` (custa o dobro). |

## Riscos

- **Quem tiver o endereço pode criar conta.** Cada pergunta gasta crédito da DeepSeek. Mantenha
  pouco crédito na DeepSeek. O limite de IA é de 20 perguntas por minuto por sessão.
- **Só dados fictícios.** As perguntas, o contexto da empresa e as imagens da guia vão para a
  DeepSeek.
- **O endereço é público e indexável.** Não publique credenciais nem dados reais no sistema.
