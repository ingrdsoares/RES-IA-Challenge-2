#!/bin/sh
# Entrada do Grafana no overlay de observabilidade. O provisionamento do Grafana não expande
# variáveis de ambiente dentro das regras de alerta; por isso o teto da cota
# (RATE_LIMIT_AI_GLOBAL_PER_DAY) entra na consulta aqui, antes de o Grafana subir. As regras
# renderizadas vão para um tmpfs; os arquivos versionados não mudam.
set -eu

destino=/etc/grafana/provisioning/alerting
for arquivo in /modelos/alerting/*.yaml; do
    sed "s/\$RATE_LIMIT_AI_GLOBAL_PER_DAY/${RATE_LIMIT_AI_GLOBAL_PER_DAY:?}/g" "$arquivo" >"$destino/$(basename "$arquivo")"
done

exec /run.sh "$@"
