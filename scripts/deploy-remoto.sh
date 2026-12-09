#!/usr/bin/env bash
# Deploy disparado pelo CD (.github/workflows/cd.yml) dentro da VM, por SSH. Também roda à mão:
#   IMAGE_TAG=<sha ou vX.Y.Z> bash scripts/deploy-remoto.sh
#
# 1. Backup do PostgreSQL antes de trocar a versão (pg_dump comprimido, com retenção).
# 2. Sobe a versão pedida com o scripts/deploy-linux.sh (mesmo caminho do deploy manual).
# 3. Confere em /api/version se a API no ar é o commit esperado.
#
# Variáveis:
#   IMAGE_TAG        tag das imagens no GHCR (obrigatória)
#   EXPECTED_SHA     commit que a API deve informar depois da subida (opcional)
#   REGISTRY         registry das imagens (padrão do compose.prod.yaml se vazio)
#   BACKUP_DIR       pasta dos backups (padrão ~/backups-socio-digital)
#   BACKUP_RETENCAO  quantos backups manter (padrão 7)
set -euo pipefail

# shellcheck source=scripts/deploy-linux.sh
source "$(dirname "${BASH_SOURCE[0]}")/deploy-linux.sh"

# Tag do GHCR: letras, números, ponto, hífen e sublinhado, até 128 caracteres.
tag_valida() {
    [[ $1 =~ ^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$ ]]
}

# Apaga os backups mais antigos, mantendo os $2 mais recentes da pasta $1.
podar_backups() {
    local dir=$1 manter=$2
    find "$dir" -maxdepth 1 -name 'postgres-*.sql.gz' -printf '%T@ %p\n' |
        sort -rn | tail -n +"$((manter + 1))" | cut -d' ' -f2- |
        while IFS= read -r f; do rm -f -- "$f"; done
}

# Dump do banco com a stack de pé. Na primeira subida não há banco ainda: pula com aviso.
backup_postgres() {
    local env_prod=$1 raiz=$2 tag=$3 dir=$4 manter=$5 usuario banco destino tmp rodando
    local prod=(docker compose -f "$raiz/backend/compose.prod.yaml" --env-file "$env_prod")
    # Erro do compose (ex.: variável faltando) não pode passar por "banco parado" e pular o backup.
    rodando=$("${prod[@]}" ps -q --status running postgres) ||
        die 'Não consegui consultar o PostgreSQL pelo compose: deploy cancelado antes do backup.'
    if [[ -z $rodando ]]; then
        echo 'PostgreSQL não está rodando (primeira subida?): backup pulado.'
        return 0
    fi
    usuario=$(env_value "$env_prod" POSTGRES_USER)
    banco=$(env_value "$env_prod" POSTGRES_DB)
    usuario=${usuario:-postgres}
    banco=${banco:-socio_digital}
    (umask 077 && mkdir -p "$dir")
    destino=$dir/postgres-$(date -u +%Y%m%dT%H%M%SZ)-antes-de-$tag.sql.gz
    tmp=$destino.parcial
    echo "Backup do PostgreSQL em $destino..."
    # Sem backup não há deploy: a versão nova pode trazer migração.
    if ! (umask 077 && "${prod[@]}" exec -T postgres pg_dump -U "$usuario" -d "$banco" --no-owner | gzip >"$tmp"); then
        rm -f -- "$tmp"
        die 'Falha no backup do PostgreSQL: deploy cancelado, nada foi alterado.'
    fi
    mv -- "$tmp" "$destino"
    podar_backups "$dir" "$manter"
}

deploy_remoto() {
    local raiz env_prod versao sha
    raiz=$(CDPATH='' cd -- "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)
    env_prod=$raiz/backend/.env.prod
    : "${IMAGE_TAG:?Defina IMAGE_TAG (SHA do commit ou vX.Y.Z publicado no GHCR).}"
    tag_valida "$IMAGE_TAG" || die "IMAGE_TAG inválida: $IMAGE_TAG"
    [[ -f $env_prod ]] || die "Falta $env_prod (veja docs/deploy-azure.md, passo 5)."
    [[ -n ${REGISTRY:-} ]] || unset REGISTRY
    export IMAGE_TAG

    backup_postgres "$env_prod" "$raiz" "$IMAGE_TAG" \
        "${BACKUP_DIR:-$HOME/backups-socio-digital}" "${BACKUP_RETENCAO:-7}"

    # O IMAGE_TAG do ambiente tem prioridade sobre o do .env.prod na interpolação do compose.
    bash "$raiz/scripts/deploy-linux.sh"

    versao=$(curl -fsS --max-time 10 http://localhost:3000/api/version) ||
        die 'A API não respondeu em http://localhost:3000/api/version depois da subida.'
    echo "Versão no ar: $versao"
    if [[ -n ${EXPECTED_SHA:-} ]]; then
        sha=$(grep -oE '"commit_sha" *: *"[^"]*"' <<<"$versao" | sed -E 's/.*"([^"]*)"$/\1/')
        [[ $sha == "$EXPECTED_SHA" ]] ||
            die "A API informa o commit $sha, mas o esperado era $EXPECTED_SHA."
    fi
}

if [[ "${BASH_SOURCE[0]}" == "$0" ]]; then
    deploy_remoto "$@"
fi
