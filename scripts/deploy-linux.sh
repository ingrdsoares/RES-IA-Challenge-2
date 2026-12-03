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

# Substitui a linha CHAVE=... (ou acrescenta no fim), preservando as demais. O valor passa pelo
# ambiente para o awk gravá-lo literal (sem interpretar &, \ ou /).
set_env_value() {
    local file=$1 key=$2 value=$3 tmp
    tmp=$(mktemp)
    K=$key V=$value awk '
        BEGIN { k = ENVIRON["K"]; v = ENVIRON["V"] }
        index($0, k "=") == 1 { print k "=" v; found = 1; next }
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

main() {
    :
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    main "$@"
fi
