#!/usr/bin/env bash
# shellcheck disable=SC2016 # as condições do check são avaliadas depois (eval), com aspas simples de propósito
# Auto-teste das funções puras de deploy-remoto.sh (sem framework).
#   bash scripts/deploy-remoto.tests.sh
set -euo pipefail
# shellcheck source=scripts/deploy-remoto.sh
source "$(dirname "${BASH_SOURCE[0]}")/deploy-remoto.sh"
check() { if ! eval "$1"; then echo "FALHOU: $2"; exit 1; fi; }

check 'tag_valida 0123456789abcdef0123456789abcdef01234567' 'SHA completo é tag válida'
check 'tag_valida v1.2.0 && tag_valida latest && tag_valida prod' 'semver e tags fixas são válidas'
check '! tag_valida ""' 'tag vazia é inválida'
check '! tag_valida "x;rm -rf /"' 'tag com ; e espaço é inválida'
check '! tag_valida "-v"' 'tag não começa com hífen'
check '! tag_valida "$(printf "a%.0s" {1..129})"' 'tag com mais de 128 caracteres é inválida'

d=$(mktemp -d)
trap 'rm -rf -- "$d"' EXIT
for i in 1 2 3 4 5; do
    touch -d "2026-12-0$i 12:00" "$d/postgres-$i.sql.gz"
done
touch "$d/outro.txt"
podar_backups "$d" 3
check '[[ $(find "$d" -name "postgres-*.sql.gz" | wc -l) == 3 ]]' 'mantém só os 3 mais recentes'
check '[[ -e $d/postgres-5.sql.gz && -e $d/postgres-3.sql.gz && ! -e $d/postgres-2.sql.gz ]]' 'apaga os mais antigos'
check '[[ -e $d/outro.txt ]]' 'não mexe em outros arquivos'

echo 'deploy-remoto.tests.sh: ok'
