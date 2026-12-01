#!/usr/bin/env bash
# Sobe o serviço de embeddings (backend/embeddings) nativo no Mac, na GPU da Apple (MPS),
# para a carga completa da base. No Docker o Mac não tem GPU e a carga em CPU leva dias.
# Uso: scripts/embeddings-mac.sh   (porta: EMBEDDINGS_PORT, padrão 18082)
# Depois: EMBEDDING_URL=http://localhost:18082 na carga (docs/guia-deepseek.md, seção 4).
# As perguntas continuam pelo serviço do Compose (porta 18081); o modelo é o mesmo.
set -euo pipefail

raiz="$(cd "$(dirname "$0")/.." && pwd)"
pasta="$raiz/backend/embeddings"
porta="${EMBEDDINGS_PORT:-18082}"

if ! command -v uv >/dev/null; then
    echo "Instale o uv: https://docs.astral.sh/uv/" >&2
    exit 1
fi
if [ ! -x "$pasta/.venv/bin/uvicorn" ]; then
    uv venv --python 3.12 "$pasta/.venv"
    uv pip install --python "$pasta/.venv/bin/python" -r "$pasta/requirements.txt"
fi

# O modelo (~1,2 GB) fica no cache do Hugging Face do usuário, fora do repositório.
cd "$pasta"
exec .venv/bin/uvicorn main:app --host 127.0.0.1 --port "$porta"
