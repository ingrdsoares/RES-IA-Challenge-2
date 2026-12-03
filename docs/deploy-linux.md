# Deploy de teste em Linux (WSL e Azure)

O script sobe a stack de produção num Linux com Docker e a publica por um túnel gratuito da
Cloudflare. Ele funciona do mesmo jeito no Ubuntu do WSL e numa VM Linux da Azure. No Windows
sem WSL, use o [deploy de teste no PC](deploy-pc.md).

O link gerado é `https://<palavras-aleatorias>.trycloudflare.com` e muda a cada subida.

## 1. Só no WSL: o Ubuntu

No PowerShell do Windows:

```powershell
wsl --install -d Ubuntu-24.04
```

Na primeira abertura, crie o usuário e a senha do Linux. Depois, no Docker Desktop, abra
**Settings > Resources > WSL integration** e deixe o Ubuntu **desligado**: o Ubuntu usa o próprio
Docker, como a VM da Azure. Feche o Docker Desktop enquanto a stack do Linux estiver no ar,
porque as portas são as mesmas.

Na Azure, comece direto no passo 2, numa VM Ubuntu 24.04.

## 2. Docker Engine e cloudflared

No Ubuntu, pelos repositórios oficiais:

```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl git python3-venv
sudo install -m 0755 -d /etc/apt/keyrings
sudo curl -fsSL https://download.docker.com/linux/ubuntu/gpg -o /etc/apt/keyrings/docker.asc
sudo chmod a+r /etc/apt/keyrings/docker.asc
echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/ubuntu $(. /etc/os-release && echo "$VERSION_CODENAME") stable" |
  sudo tee /etc/apt/sources.list.d/docker.list >/dev/null
curl -fsSL https://pkg.cloudflare.com/cloudflare-main.gpg | sudo tee /usr/share/keyrings/cloudflare-main.gpg >/dev/null
echo 'deb [signed-by=/usr/share/keyrings/cloudflare-main.gpg] https://pkg.cloudflare.com/cloudflared any main' |
  sudo tee /etc/apt/sources.list.d/cloudflared.list >/dev/null
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin cloudflared
sudo usermod -aG docker "$USER"
```

Feche e abra o terminal para o grupo `docker` valer. Confira: `docker run --rm hello-world`.

## 3. Repositório e configuração

Clone dentro do Linux, não em `/mnt/c` ou `/mnt/e`: pelo disco do Windows, o Docker e o Git ficam lentos.

```bash
cd ~
git clone https://github.com/ingrdsoares/RES-IA-Challenge-2.git
cd RES-IA-Challenge-2
cp backend/.env.prod.example backend/.env.prod
chmod 600 backend/.env.prod
```

Preencha `backend/.env.prod` como na [tabela do deploy no PC](deploy-pc.md#configurar-uma-vez). Se você já
tem o arquivo preenchido no Windows, copie-o, por exemplo
`cp /mnt/e/RES-IA-Challenge-2/backend/.env.prod backend/.env.prod`. `FRONTEND_URL`,
`ALLOWED_ORIGINS` e `S3_PUBLIC_ENDPOINT` o script preenche a cada subida.

## 4. Subir

```bash
bash scripts/deploy-linux.sh
```

O script abre o túnel, grava o endereço no `.env.prod`, baixa as imagens, sobe tudo e confere o
`/ready`. No fim, ele imprime `Sócio Digital no ar: https://...`. No WSL, deixe um
terminal do Ubuntu aberto enquanto o grupo testa: sem nenhum, o WSL pode desligar o Ubuntu. Se
o Ubuntu ou a VM reiniciar, rode o script de novo, porque o túnel não volta sozinho. A primeira subida baixa as
imagens e o modelo de embeddings, alguns GB no total. Para atualizar para a versão mais nova da
`main`, rode o mesmo comando.

## 5. Primeiro uso: dados

Os volumes do Linux começam vazios. Com a stack de pé, faça uma vez:

1. **Base do `/rag/query`.** Use o snapshot do DVC, que é **parcial**: 6.975 de 153.001 trechos.

   ```bash
   python3 -m venv ~/.venv-deploy && ~/.venv-deploy/bin/pip install -q httpx dvc
   ```

   No WSL, copie o snapshot do clone do Windows:
   `mkdir -p data/qdrant && cp -r /mnt/e/RES-IA-Challenge-2/data/qdrant/snapshots data/qdrant/`.
   Na Azure, baixe-o do DagsHub. O remoto exige login: use seu usuário e um token de acesso do
   DagsHub. A opção `--local` grava a credencial em `.dvc/config.local`, que fica fora do Git.

   ```bash
   ~/.venv-deploy/bin/dvc remote modify --local dagshub user SEU_USUARIO
   ~/.venv-deploy/bin/dvc remote modify --local dagshub password SEU_TOKEN
   ~/.venv-deploy/bin/dvc pull data/qdrant/snapshots.dvc
   ```

   Depois, nos dois casos:

   ```bash
   ~/.venv-deploy/bin/python scripts/qdrant_snapshot.py restaurar --qdrant http://localhost:6333
   ```

   Esperado: `knowledge_base_v2: 6975 pontos (esperado 6975) ok`.

2. **Catálogo de normas do Assistente**, com o excerto de referência da LC 123/2006:

   ```bash
   docker compose -f backend/compose.prod.yaml --env-file backend/.env.prod run --rm -v "$PWD/data/referencias:/ref:ro" api python -m app.legal.cli ingest --file /ref/lc123-art13.md --metadata /ref/lc123-art13.json --key lc123-art13-caput-2007-07
   ```

   Para testar, crie uma conta pelo link, cadastre uma empresa e pergunte "Qual a periodicidade
   do recolhimento pelo documento único de arrecadação no Simples Nacional?". A resposta cita
   `[1] LC 123/2006 — art. 13`.

## Parar

```bash
bash scripts/deploy-linux.sh --parar
```

Esse comando derruba o túnel e remove os containers. Os dados ficam nos volumes
`socio-digital-prod_*`, e a próxima subida os reaproveita.
No WSL, para voltar ao Docker Desktop, rode o comando acima e abra o Docker Desktop.

## Problemas comuns

| Sintoma | Causa e saída |
|---|---|
| `O Docker não está rodando` | `sudo systemctl start docker`. No WSL, o systemd vem ligado no Ubuntu 24.04. |
| `Sem permissão no Docker` | O grupo `docker` ainda não vale: feche e abra o terminal. No WSL, se não bastar, rode `wsl --shutdown` no Windows. |
| `failed to parse quick Tunnel ID` | A Cloudflare limita túneis gratuitos seguidos. Espere alguns minutos e rode de novo. |
| Aviso: o link ainda não respondeu daqui | O DNS da sua rede ainda não conhece o endereço novo. Em outra rede, ou depois de alguns minutos, o link abre. |
| Porta 3000 ou 5432 ocupada | A stack do Docker Desktop está de pé. Pare-a com `scripts\deploy-pc.ps1 -Parar` e feche o Docker Desktop. |

## Riscos e próximo passo

Os riscos são os do [deploy no PC](deploy-pc.md#riscos-deste-teste): o link é aberto a quem o
tiver, use só dados fictícios, e a máquina precisa ficar ligada.

Na Azure, este roteiro vale numa VM Ubuntu a partir do passo 2. O endereço fixo vem depois, por
um túnel com domínio próprio ou pelo ingress da Azure. Quando isso existir, troque
`FRONTEND_URL`, `ALLOWED_ORIGINS` e `S3_PUBLIC_ENDPOINT` pelo domínio e deixe de abrir o túnel
gratuito.
