#!/usr/bin/env bash
# Deploy de teste em Linux (Ubuntu no WSL ou VM da Azure): sobe a stack de produção (imagens do
# GHCR) e a publica por um Cloudflare Tunnel gratuito. Guia: docs/deploy-linux.md
#
#   bash scripts/deploy-linux.sh           # sobe e imprime o link
#   bash scripts/deploy-linux.sh --parar   # derruba túnel e stack
set -euo pipefail

# Endereço gerado pelo cloudflared, lido do stdin. Exige subdomínio com hífen: ignora
# api.trycloudflare.com, que aparece nas mensagens de erro.
tunnel_url() {
    grep -oE 'https://[a-z0-9]+(-[a-z0-9]+)+\.trycloudflare\.com' | head -n 1 || true
}

# Substitui a linha CHAVE=... (ou acrescenta no fim), preservando as demais; repetições da
# chave saem, para o script e o compose lerem o mesmo valor. O valor passa pelo
# ambiente para o awk gravá-lo literal (sem interpretar &, \ ou /).
set_env_value() {
    local file=$1 key=$2 value=$3 tmp
    tmp=$(mktemp)
    K=$key V=$value awk '
        BEGIN { k = ENVIRON["K"]; v = ENVIRON["V"] }
        index($0, k "=") == 1 { if (!found) print k "=" v; found = 1; next }
        { print }
        END { if (!found) print k "=" v }
    ' "$file" >"$tmp"
    cat "$tmp" >"$file"
    rm -f "$tmp"
}

# Encerra o cloudflared da subida anterior. Confere o nome: depois de reiniciar a máquina, o
# mesmo PID pode ser de outro programa.
stop_tunnel() {
    local pid_file=$1 pid
    [[ -e $pid_file ]] || return 0
    pid=$(<"$pid_file")
    if [[ $(ps -p "$pid" -o comm= 2>/dev/null) == cloudflared ]]; then
        kill "$pid" 2>/dev/null || true
    fi
    rm -f "$pid_file"
}

# Valor da última linha CHAVE=... (vazio se a chave não existe), como o compose lê. Ignora o CR de
# um arquivo vindo do Windows.
env_value() {
    K=$2 awk 'BEGIN { k = ENVIRON["K"] "=" } index($0, k) == 1 { v = substr($0, length(k) + 1); sub(/\r$/, "", v) } END { print v }' "$1"
}

die() { echo "$*" >&2; exit 1; }

# Tenta a URL algumas vezes; sucesso quando /ready responde 200.
ready() {
    local url=$1 tentativas=$2 i
    for ((i = 0; i < tentativas; i++)); do
        curl -fs -o /dev/null --max-time 10 "$url" && return 0
        sleep 3
    done
    return 1
}

# Abre o túnel gratuito e põe o endereço em $url. Usa log, pid_file e url do main (escopo dinâmico).
abrir_tunel() {
    local pid i
    echo 'Abrindo o túnel...'
    rm -f "$log"
    nohup cloudflared tunnel --no-autoupdate --url http://localhost:3000 >"$log" 2>&1 &
    pid=$!
    echo "$pid" >"$pid_file"
    url=
    for ((i = 0; i < 60; i++)); do
        sleep 1
        url=$(tunnel_url <"$log")
        [[ -n $url ]] && break
        kill -0 "$pid" 2>/dev/null || break # o cloudflared morreu: não adianta esperar
    done
    if [[ -z $url ]]; then
        kill "$pid" 2>/dev/null || true
        rm -f "$pid_file"
        tail -n 20 "$log" >&2 || true
        die 'O cloudflared não informou o endereço em 60 s. Confira a internet e o log acima. Com "failed to parse quick Tunnel ID", a Cloudflare limitou os túneis gratuitos: espere alguns minutos e rode de novo.'
    fi
}

main() {
    local raiz env_prod estado log pid_file url k erro dominio faltam=()
    # Um argumento errado (ex.: --stop) não pode subir a stack e abrir um túnel público.
    case ${1:-} in
        '' | --parar) ;;
        *) die "Uso: bash scripts/deploy-linux.sh [--parar]" ;;
    esac
    raiz=$(CDPATH='' cd -- "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
    env_prod=$raiz/backend/.env.prod
    local arquivos=(-f "$raiz/backend/compose.prod.yaml") prod
    estado=${XDG_STATE_HOME:-$HOME/.local/state}/socio-digital-tunel
    log=$estado/cloudflared.log
    pid_file=$estado/cloudflared.pid

    for k in docker curl; do
        command -v "$k" >/dev/null || die "Instale o $k e deixe-o no PATH (veja docs/deploy-linux.md)."
    done
    if ! erro=$(docker info 2>&1 >/dev/null); then
        [[ $erro == *"permission denied"* ]] &&
            die 'Sem permissão no Docker: seu usuário entrou no grupo docker, mas o terminal ainda não sabe. Feche e abra o terminal (no WSL, se não bastar: wsl --shutdown no Windows).'
        die 'O Docker não está rodando. Inicie-o (sudo systemctl start docker) e tente de novo.'
    fi
    [[ -f $env_prod ]] ||
        die 'Copie backend/.env.prod.example para backend/.env.prod e preencha os segredos (veja docs/deploy-linux.md).'
    for k in POSTGRES_PASSWORD S3_ACCESS_KEY S3_SECRET_KEY DEEPSEEK_API_KEY; do
        grep -q "^$k=[^[:space:]]" "$env_prod" || faltam+=("$k")
    done
    # Com o overlay de observabilidade, o Grafana e os alertas exigem estas também.
    if [[ $(env_value "$env_prod" OBSERVABILIDADE) == true ]]; then
        for k in GRAFANA_ADMIN_PASSWORD GRAFANA_READER_PASSWORD ALERT_EMAILS; do
            grep -q "^$k=[^[:space:]]" "$env_prod" || faltam+=("$k")
        done
    fi
    ((${#faltam[@]} == 0)) || die "Preencha em backend/.env.prod: ${faltam[*]}."

    # Endereço fixo (VM da Azure): o cloudflared do compose.azure.yaml liga o túnel nomeado da
    # Cloudflare ao frontend; não há túnel gratuito nem porta aberta na VM.
    dominio=$(env_value "$env_prod" DOMINIO_PUBLICO)
    dominio=${dominio#https://}
    dominio=${dominio#http://}
    dominio=${dominio%/}
    [[ -n $dominio ]] && set_env_value "$env_prod" DOMINIO_PUBLICO "$dominio"
    [[ -z $dominio || -n $(env_value "$env_prod" CLOUDFLARE_TUNNEL_TOKEN) ]] ||
        die 'Com DOMINIO_PUBLICO, preencha CLOUDFLARE_TUNNEL_TOKEN em backend/.env.prod (veja docs/deploy-azure.md).'
    if [[ -n $dominio ]]; then
        arquivos+=(-f "$raiz/backend/compose.azure.yaml")
    else
        command -v cloudflared >/dev/null ||
            die 'Instale o cloudflared e deixe-o no PATH (veja docs/deploy-linux.md).'
    fi
    # Observabilidade é opcional (Prometheus, exportadores e Grafana): OBSERVABILIDADE=true liga o
    # overlay. Desligado, a stack é a de sempre.
    if [[ $(env_value "$env_prod" OBSERVABILIDADE) == true ]]; then
        arquivos+=(-f "$raiz/backend/compose.observability.yaml")
    fi
    prod=(docker compose "${arquivos[@]}" --env-file "$env_prod")

    mkdir -p "$estado"
    stop_tunnel "$pid_file"

    if [[ ${1:-} == --parar ]]; then
        # down, não stop: com restart: always, o Docker sobe de novo containers só parados quando
        # reinicia (ex.: WSL ou VM religados). Os volumes, com os dados, ficam.
        "${prod[@]}" down
        echo 'Túnel e stack de produção parados.'
        return
    fi

    if [[ -n $dominio ]]; then
        url=https://$dominio
    else
        abrir_tunel
    fi
    set_env_value "$env_prod" FRONTEND_URL "$url"
    set_env_value "$env_prod" ALLOWED_ORIGINS "[\"$url\",\"http://localhost:3000\"]"
    # Links do Leitor e dos anexos saem pelo túnel; o nginx do frontend encaminha ao storage.
    set_env_value "$env_prod" S3_PUBLIC_ENDPOINT "$url"
    grep -q '^IMAGE_TAG=' "$env_prod" || set_env_value "$env_prod" IMAGE_TAG latest

    echo 'Baixando as imagens e subindo a stack de produção...'
    "${prod[@]}" pull
    "${prod[@]}" up -d --remove-orphans --wait --wait-timeout 900

    ready http://localhost:3000/api/ready 10 ||
        die "A stack subiu, mas http://localhost:3000/api/ready não respondeu. Veja: ${prod[*]} logs api"
    echo
    echo "Sócio Digital no ar: $url"
    if [[ -n $dominio ]]; then
        ready "$url/api/ready" 20 ||
            echo "Aviso: o endereço ainda não respondeu. Confira no painel da Cloudflare se o túnel está Healthy e se o hostname público $dominio aponta para http://frontend:80."
    else
        echo 'Mande o link só para o grupo. Ele muda a cada subida.'
        ready "$url/api/ready" 20 ||
            echo 'Aviso: o link ainda não respondeu daqui. O DNS desta rede pode levar alguns minutos para conhecer o endereço novo; em outra rede ele já deve abrir.'
    fi
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    main "$@"
fi
