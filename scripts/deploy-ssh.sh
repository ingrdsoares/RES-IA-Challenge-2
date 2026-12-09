#!/usr/bin/env bash
# Roda no GitHub Actions (cd.yml): entra na VM por SSH, atualiza o clone na main e chama o
# scripts/deploy-remoto.sh com a tag pedida. Não roda à mão; na VM use deploy-remoto.sh direto.
#
# Variáveis (secrets e vars do GitHub Environment do job):
#   DEPLOY_HOST, DEPLOY_USER, DEPLOY_SSH_KEY, DEPLOY_KNOWN_HOSTS   alvo e credenciais (secrets)
#   DEPLOY_DIR        pasta do clone na VM, relativa ao home (padrão RES-IA-Challenge-2)
#   IMAGE_TAG         tag das imagens; EXPECTED_SHA, commit que a API deve informar (opcional)
#   REGISTRY          registry das imagens (ex.: ghcr.io/<dono>/<repo>)
#   ALVO_OPCIONAL     "true": sem DEPLOY_HOST, avisa e sai com sucesso (ambiente sem servidor)
set -euo pipefail

aviso() { echo "::warning::$*"; }
erro() { echo "::error::$*" >&2; exit 1; }

if [[ -z ${DEPLOY_HOST:-} ]]; then
    msg="Ambiente sem servidor configurado (secret DEPLOY_HOST vazio): deploy não executado."
    if [[ ${ALVO_OPCIONAL:-} == true ]]; then
        aviso "$msg"
        echo "### Deploy não executado: $msg" >>"${GITHUB_STEP_SUMMARY:-/dev/null}"
        exit 0
    fi
    erro "$msg"
fi
for v in DEPLOY_USER DEPLOY_SSH_KEY DEPLOY_KNOWN_HOSTS IMAGE_TAG; do
    [[ -n ${!v:-} ]] || erro "Falta $v no GitHub Environment (veja docs/deploy-azure.md, seção 7)."
done
[[ $IMAGE_TAG =~ ^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$ ]] || erro "IMAGE_TAG inválida: $IMAGE_TAG"
[[ -z ${EXPECTED_SHA:-} || $EXPECTED_SHA =~ ^[0-9a-f]{40}$ ]] || erro "EXPECTED_SHA inválido."
[[ -z ${REGISTRY:-} || $REGISTRY =~ ^[a-z0-9./_-]+$ ]] || erro "REGISTRY inválido: $REGISTRY"
dir=${DEPLOY_DIR:-RES-IA-Challenge-2}
[[ $dir =~ ^[A-Za-z0-9._/-]+$ && $dir != *..* ]] || erro "DEPLOY_DIR inválido: $dir"

ssh_dir=$(mktemp -d)
trap 'rm -rf -- "$ssh_dir"' EXIT
(umask 077 && printf '%s\n' "$DEPLOY_SSH_KEY" >"$ssh_dir/chave" && printf '%s\n' "$DEPLOY_KNOWN_HOSTS" >"$ssh_dir/known_hosts")

# Valores já validados acima; %q protege o comando remoto mesmo assim. O $(git ...) roda na VM.
# shellcheck disable=SC2016
remoto=$(printf 'set -euo pipefail; cd %q; git fetch -q --prune origin; git checkout -q main; git pull -q --ff-only origin main; echo "Clone na VM em $(git rev-parse --short HEAD)"; IMAGE_TAG=%q EXPECTED_SHA=%q REGISTRY=%q bash scripts/deploy-remoto.sh' \
    "$dir" "$IMAGE_TAG" "${EXPECTED_SHA:-}" "${REGISTRY:-}")

ssh -i "$ssh_dir/chave" \
    -o UserKnownHostsFile="$ssh_dir/known_hosts" -o StrictHostKeyChecking=yes \
    -o BatchMode=yes -o ConnectTimeout=20 -o ServerAliveInterval=30 \
    "$DEPLOY_USER@$DEPLOY_HOST" "bash -c $(printf %q "$remoto")"

{
    # O resumo de um repositório público é público: o endereço do servidor (secret) não entra nele.
    echo "### Deploy concluído"
    echo "- Tag das imagens: \`$IMAGE_TAG\`"
    if [[ -n ${EXPECTED_SHA:-} ]]; then
        echo "- Commit conferido em /api/version: \`$EXPECTED_SHA\`"
    fi
} >>"${GITHUB_STEP_SUMMARY:-/dev/null}"
