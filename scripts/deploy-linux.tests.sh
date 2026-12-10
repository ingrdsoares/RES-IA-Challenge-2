#!/usr/bin/env bash
# shellcheck disable=SC2034 # variáveis usadas dentro das condições do check (eval)
# Auto-teste das funções puras de deploy-linux.sh (sem framework).
#   bash scripts/deploy-linux.tests.sh
set -euo pipefail
# shellcheck source=deploy-linux.sh
source "$(dirname "${BASH_SOURCE[0]}")/deploy-linux.sh"
check() { if ! eval "$1"; then echo "FALHOU: $2"; exit 1; fi; }

log=$'2026-12-03T12:00:00Z INF |  https://brave-otter-12ab.trycloudflare.com  |\n2026-12-03T12:00:01Z INF Registered tunnel connection'
check '[[ "$(tunnel_url <<<"$log")" == https://brave-otter-12ab.trycloudflare.com ]]' 'tunnel_url acha o endereço'
check '[[ "$(tunnel_url <<<"https://api.trycloudflare.com/ é o serviço; https://x-y.trycloudflare.com/")" == https://x-y.trycloudflare.com ]]' 'tunnel_url devolve sem barra e ignora api.'
check '[[ -z "$(tunnel_url <<<"ERR failed to request quick Tunnel")" ]]' 'tunnel_url sem endereço'

f=$(mktemp)
printf 'A=1\nFRONTEND_URL=https://velho.trycloudflare.com\nB=2' >"$f"
set_env_value "$f" FRONTEND_URL https://novo.trycloudflare.com
set_env_value "$f" FRONTEND_URL https://novo.trycloudflare.com
set_env_value "$f" ALLOWED_ORIGINS '["https://novo.trycloudflare.com","http://localhost:3000"]'
set_env_value "$f" X 'a&b/c\d'
check '[[ $(grep -c "^FRONTEND_URL=" "$f") == 1 ]]' 'set_env_value substitui sem duplicar'
check 'grep -qxF "FRONTEND_URL=https://novo.trycloudflare.com" "$f"' 'valor novo gravado'
check 'grep -qxF "ALLOWED_ORIGINS=[\"https://novo.trycloudflare.com\",\"http://localhost:3000\"]" "$f"' 'chave nova acrescentada literal'
check 'grep -qxF "X=a&b/c\d" "$f"' 'valor com & / \ gravado literal'
check 'grep -qxF A=1 "$f" && grep -qxF B=2 "$f"' 'demais linhas preservadas'
set_env_value "$f" K 'x/y=z'
check '[[ $(env_value "$f" K) == "x/y=z" ]]' 'env_value devolve o valor com / e ='
check '[[ -z $(env_value "$f" NAO_EXISTE) ]]' 'env_value vazio para chave ausente'
printf 'R=
R=ultimo
' >>"$f" # chave repetida: vale a última, como no compose
check '[[ $(env_value "$f" R) == ultimo ]]' 'env_value devolve a última ocorrência'
printf 'D=exemplo.cloudapp.azure.com\r\n' >>"$f" # .env.prod copiado do Windows (CRLF)
check '[[ $(env_value "$f" D) == exemplo.cloudapp.azure.com ]]' 'env_value ignora o CR do CRLF'
rm -f "$f"

# PID reaproveitado por outro programa: não pode matá-lo.
sleep 30 &
outro=$!
pid_file=$(mktemp)
echo "$outro" >"$pid_file"
stop_tunnel "$pid_file"
check 'kill -0 "$outro" 2>/dev/null' 'stop_tunnel não mata processo que não é cloudflared'
check '[[ ! -e "$pid_file" ]]' 'stop_tunnel apaga o arquivo de PID'
kill "$outro"
stop_tunnel "$pid_file" # sem arquivo: não falha
# Um cloudflared de verdade (aqui, uma cópia do sleep com esse nome) é encerrado. Só onde o ps
# aceita -o comm= (Linux); o ps do Git Bash não aceita.
if ps -p $$ -o comm= >/dev/null 2>&1; then
    bin_falso=$(mktemp -d)
    cp "$(command -v sleep)" "$bin_falso/cloudflared"
    "$bin_falso/cloudflared" 30 &
    tunel=$!
    echo "$tunel" >"$pid_file"
    stop_tunnel "$pid_file"
    sleep 0.2
    check '! kill -0 "$tunel" 2>/dev/null' 'stop_tunnel encerra o cloudflared do PID salvo'
    rm -rf "$bin_falso"
fi

# main com docker, cloudflared e curl falsos: só caminhos que param antes de abrir o túnel.
stubs=$(mktemp -d)
printf '#!/bin/sh
exit 0
' >"$stubs/cloudflared"
cp "$stubs/cloudflared" "$stubs/curl"
printf '#!/bin/sh
echo "permission denied while trying to connect to the docker API at unix:///var/run/docker.sock" >&2
exit 1
' >"$stubs/docker"
chmod +x "$stubs"/*
script=$(dirname "${BASH_SOURCE[0]}")/deploy-linux.sh
saida=$(PATH=$stubs:$PATH bash "$script" 2>&1 || true)
check '[[ $saida == *"grupo docker"* ]]' 'sem permissão no socket: manda reabrir o terminal, não iniciar o Docker'
saida=$(PATH=$stubs:$PATH bash "$script" --stop 2>&1) && check false 'argumento desconhecido falha'
check '[[ $saida == *"Uso:"* ]]' 'argumento desconhecido mostra o uso em vez de subir'
rm -rf "$stubs"

# --parar remove os containers (down): com restart: always, um stop volta a subir tudo quando o
# Docker reinicia. Cópia do script com .env.prod falso e docker que registra os argumentos.
falso=$(mktemp -d)
mkdir -p "$falso/scripts" "$falso/backend" "$falso/bin"
cp "$script" "$falso/scripts/"
printf 'POSTGRES_PASSWORD=x
S3_ACCESS_KEY=x
S3_SECRET_KEY=x
DEEPSEEK_API_KEY=x
' >"$falso/backend/.env.prod"
printf '#!/bin/sh
echo "$*" >>"%s/docker.log"
' "$falso" >"$falso/bin/docker"
printf '#!/bin/sh
exit 0
' >"$falso/bin/cloudflared"
cp "$falso/bin/cloudflared" "$falso/bin/curl"
chmod +x "$falso/bin"/*
# Caminho relativo com CDPATH exportado: o cd não pode imprimir a pasta dentro da raiz.
(cd "$falso" && CDPATH=. PATH=$falso/bin:$PATH XDG_STATE_HOME=$falso/estado bash scripts/deploy-linux.sh --parar >/dev/null)
check 'grep -q "compose .* down$" "$falso/docker.log"' '--parar remove os containers (down), mesmo com CDPATH'
check '! grep -q " stop$" "$falso/docker.log"' '--parar não usa stop'

# Endereço fixo (Azure): DOMINIO_PUBLICO no .env.prod, mesmo escrito com https:// e barra.
# Não abre o túnel gratuito, grava https://<host> e sobe com o overlay do túnel nomeado.
fixo=https://app.socio-digital.com.br
rm -f "$falso/docker.log"
printf 'DOMINIO_PUBLICO=
DOMINIO_PUBLICO=%s/
' "$fixo" >>"$falso/backend/.env.prod" # vazio do example + o do guia
printf '#!/bin/sh
echo chamado >>"%s/cloudflared.log"
exit 1
' "$falso" >"$falso/bin/cloudflared"
# Sem o token, o túnel nomeado não sobe: para antes do compose.
saida=$(PATH=$falso/bin:$PATH XDG_STATE_HOME=$falso/estado bash "$falso/scripts/deploy-linux.sh" 2>&1) && check false 'modo fixo sem token falha'
check '[[ $saida == *CLOUDFLARE_TUNNEL_TOKEN* ]]' 'modo fixo sem token pede CLOUDFLARE_TUNNEL_TOKEN'
check '! grep -q " up " "$falso/docker.log"' 'modo fixo sem token não sobe a stack'
echo 'CLOUDFLARE_TUNNEL_TOKEN=eyJ-falso' >>"$falso/backend/.env.prod"
PATH=$falso/bin:$PATH XDG_STATE_HOME=$falso/estado bash "$falso/scripts/deploy-linux.sh" >/dev/null
check 'grep -qxF "FRONTEND_URL=$fixo" "$falso/backend/.env.prod"' 'modo fixo grava FRONTEND_URL https://<host>'
check 'grep -qxF "S3_PUBLIC_ENDPOINT=$fixo" "$falso/backend/.env.prod"' 'modo fixo grava S3_PUBLIC_ENDPOINT'
check 'grep -qxF "ALLOWED_ORIGINS=[\"$fixo\",\"http://localhost:3000\"]" "$falso/backend/.env.prod"' 'modo fixo grava ALLOWED_ORIGINS'
check 'grep -q "compose.azure.yaml.* up " "$falso/docker.log"' 'modo fixo sobe com o overlay do túnel nomeado'
check 'grep -q " up .*--remove-orphans" "$falso/docker.log"' 'up remove containers de outro modo (ex.: o cloudflared nomeado ao voltar para o túnel gratuito)'
check '[[ ! -e $falso/cloudflared.log ]]' 'modo fixo não abre o túnel gratuito'
check '[[ $(grep -c "^DOMINIO_PUBLICO=" "$falso/backend/.env.prod") == 1 ]]' 'modo fixo deixa uma linha DOMINIO_PUBLICO'
check 'grep -qxF "DOMINIO_PUBLICO=${fixo#https://}" "$falso/backend/.env.prod"' 'modo fixo grava o host puro'
PATH=$falso/bin:$PATH XDG_STATE_HOME=$falso/estado bash "$falso/scripts/deploy-linux.sh" --parar >/dev/null
check 'grep -q "compose.azure.yaml.* down$" "$falso/docker.log"' '--parar no modo fixo derruba também o cloudflared'
rm -rf "$falso"

# Observabilidade: OBSERVABILIDADE=true exige as variáveis do Grafana e inclui o overlay; sem a
# flag, a stack é a de sempre.
falso=$(mktemp -d)
mkdir -p "$falso/scripts" "$falso/backend" "$falso/bin"
cp "$script" "$falso/scripts/"
printf '#!/bin/sh
echo "$*" >>"%s/docker.log"
' "$falso" >"$falso/bin/docker"
cp "$falso/bin/docker" "$falso/bin/cloudflared"
cp "$falso/bin/docker" "$falso/bin/curl"
chmod +x "$falso/bin"/*
base='POSTGRES_PASSWORD=x
S3_ACCESS_KEY=x
S3_SECRET_KEY=x
DEEPSEEK_API_KEY=x'
printf '%s\nOBSERVABILIDADE=true\n' "$base" >"$falso/backend/.env.prod"
saida=$(PATH=$falso/bin:$PATH XDG_STATE_HOME=$falso/estado bash "$falso/scripts/deploy-linux.sh" --parar 2>&1) && check false 'observabilidade sem as variáveis do Grafana falha'
check '[[ $saida == *GRAFANA_ADMIN_PASSWORD* && $saida == *ALERT_EMAILS* ]]' 'observabilidade sem variáveis: lista as que faltam'
check '! grep -qs compose "$falso/docker.log"' 'observabilidade sem variáveis: não chama o compose'
printf '%s\nOBSERVABILIDADE=true\nGRAFANA_ADMIN_PASSWORD=x\nGRAFANA_READER_PASSWORD=x\nALERT_EMAILS=a@x.test\n' "$base" >"$falso/backend/.env.prod"
PATH=$falso/bin:$PATH XDG_STATE_HOME=$falso/estado bash "$falso/scripts/deploy-linux.sh" --parar >/dev/null
check 'grep -q "compose.observability.yaml.* down$" "$falso/docker.log"' 'OBSERVABILIDADE=true inclui o overlay no compose'
rm -f "$falso/docker.log"
printf '%s\nOBSERVABILIDADE=false\n' "$base" >"$falso/backend/.env.prod"
PATH=$falso/bin:$PATH XDG_STATE_HOME=$falso/estado bash "$falso/scripts/deploy-linux.sh" --parar >/dev/null
check '! grep -q "observability" "$falso/docker.log"' 'OBSERVABILIDADE=false mantém a stack de antes'
rm -rf "$falso"
echo ok
