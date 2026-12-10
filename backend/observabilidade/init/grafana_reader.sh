#!/bin/sh
# Papel de leitura do Grafana. Roda a cada `up` do overlay de observabilidade e é idempotente:
# cria o papel se faltar, reaplica a senha de GRAFANA_READER_PASSWORD e concede só USAGE no esquema
# observabilidade e SELECT nas suas views. Nada além disso: sem acesso a accounts ou a qualquer
# tabela do esquema public.
#
# O ALTER DEFAULT PRIVILEGES cobre views criadas depois (a migração 0019 roda em paralelo ao init
# no `up`, então o GRANT ON ALL TABLES sozinho pode chegar antes delas).
set -eu

: "${GRAFANA_READER_PASSWORD:?GRAFANA_READER_PASSWORD obrigatoria}"

psql -v ON_ERROR_STOP=1 -v senha="$GRAFANA_READER_PASSWORD" <<'SQL'
SELECT 'CREATE ROLE grafana_reader LOGIN' WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'grafana_reader') \gexec
ALTER ROLE grafana_reader LOGIN PASSWORD :'senha';
CREATE SCHEMA IF NOT EXISTS observabilidade;
GRANT USAGE ON SCHEMA observabilidade TO grafana_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA observabilidade TO grafana_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA observabilidade GRANT SELECT ON TABLES TO grafana_reader;
SQL
