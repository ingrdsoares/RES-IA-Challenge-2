"""Snapshots das coleções do Qdrant versionados no DVC (remote DagsHub).

    python scripts/qdrant_snapshot.py salvar      # Qdrant -> data/qdrant/*.snapshot + manifest.json
    dvc add data/qdrant/snapshots && dvc push     # versiona e envia ao DagsHub
    dvc pull && python scripts/qdrant_snapshot.py restaurar   # recria as coleções

O manifest.json fica no Git: diz o que cada versão contém sem baixar nada.
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

import httpx

PASTA = Path(__file__).resolve().parents[1] / "data" / "qdrant"
SNAPSHOTS = PASTA / "snapshots"
MANIFESTO = PASTA / "manifest.json"
COLECOES = ("knowledge_base_v2", "legal_versions_v1")
# Trechos do recorte público (data/recorte-rag-v1) carregados por inteiro; abaixo disso a base
# está parcial e as respostas podem citar normas antigas (ex.: limite do MEI de R$ 60 mil).
ESPERADO = {"knowledge_base_v2": 153_001}


def salvar(cliente: httpx.Client) -> None:
    SNAPSHOTS.mkdir(parents=True, exist_ok=True)
    manifesto = {
        "gerado_em": datetime.now(UTC).isoformat(timespec="seconds"),
        "qdrant": cliente.get("/").raise_for_status().json()["version"],
        "colecoes": {},
    }
    for nome in COLECOES:
        info = cliente.get(f"/collections/{nome}").raise_for_status().json()["result"]
        snap = cliente.post(f"/collections/{nome}/snapshots", params={"wait": "true"})
        snap = snap.raise_for_status().json()["result"]["name"]
        destino = SNAPSHOTS / f"{nome}.snapshot"
        with cliente.stream("GET", f"/collections/{nome}/snapshots/{snap}") as resposta:
            resposta.raise_for_status()
            with destino.open("wb") as arquivo:
                for bloco in resposta.iter_bytes(1 << 20):
                    arquivo.write(bloco)
        # O snapshot já está no disco; não deixa cópia ocupando o volume do Qdrant.
        cliente.delete(f"/collections/{nome}/snapshots/{snap}").raise_for_status()
        pontos = info["points_count"]
        esperado = ESPERADO.get(nome)
        manifesto["colecoes"][nome] = {
            "pontos": pontos,
            "vetores": info["config"]["params"]["vectors"],
            "esperado": esperado,
            "completa": esperado is None or pontos >= esperado,
            "bytes": destino.stat().st_size,
        }
        print(f"{nome}: {pontos} pontos -> {destino.name} ({destino.stat().st_size:,} bytes)")
    MANIFESTO.write_text(json.dumps(manifesto, ensure_ascii=False, indent=2) + "\n", "utf-8")


def restaurar(cliente: httpx.Client, nome: str, arquivo: Path) -> int:
    """Recria `nome` a partir do arquivo (substitui a coleção, se existir) e devolve os pontos."""
    with arquivo.open("rb") as dados:
        cliente.post(
            f"/collections/{nome}/snapshots/upload",
            params={"priority": "snapshot", "wait": "true"},
            files={"snapshot": (arquivo.name, dados)},
        ).raise_for_status()
    return cliente.get(f"/collections/{nome}").raise_for_status().json()["result"]["points_count"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("acao", choices=("salvar", "restaurar"))
    parser.add_argument("--qdrant", default="http://localhost:6333")
    args = parser.parse_args()
    with httpx.Client(base_url=args.qdrant, timeout=None) as cliente:
        if args.acao == "salvar":
            salvar(cliente)
            return 0
        manifesto = json.loads(MANIFESTO.read_text("utf-8"))
        falhou = False
        for nome, dados in manifesto["colecoes"].items():
            pontos = restaurar(cliente, nome, SNAPSHOTS / f"{nome}.snapshot")
            ok = pontos == dados["pontos"]
            falhou |= not ok
            print(
                f"{nome}: {pontos} pontos (esperado {dados['pontos']}) {'ok' if ok else 'DIVERGE'}"
            )
        return 1 if falhou else 0


if __name__ == "__main__":
    sys.exit(main())
