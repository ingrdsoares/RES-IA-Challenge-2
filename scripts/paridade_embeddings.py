"""Confere se dois serviços de embeddings geram os mesmos vetores.

Rode antes de carregar a base com um serviço diferente do que codifica as perguntas
(ex.: nativo no Mac, MPS, contra o do Compose, CPU). Sai com código 1 se algum par divergir.

    python scripts/paridade_embeddings.py http://localhost:18081 http://localhost:18082
"""

import math
import sys

import httpx

PREFIXO = (
    "Instruct: Given a web search query, retrieve relevant passages that answer the query\nQuery:"
)
TRECHO = (
    "Art. 18-A. O Microempreendedor Individual - MEI poderá optar pelo recolhimento dos "
    "impostos e contribuições abrangidos pelo Simples Nacional em valores fixos mensais, "
    "independentemente da receita bruta por ele auferida no mês. § 1º Para os efeitos desta "
    "Lei Complementar, considera-se MEI quem tenha auferido receita bruta, no ano-calendário "
    "anterior, de até R$ 81.000,00 (oitenta e um mil reais)."
)
TEXTOS = [
    PREFIXO + "Qual o limite de faturamento anual do MEI?",
    PREFIXO + "Débito com a Receita pode excluir a empresa do Simples Nacional?",
    TRECHO,
    TRECHO * 12,  # trecho longo, perto do tamanho máximo de um chunk
    "ICMS",
]
MINIMO = 0.99


def vetores(url: str) -> list[list[float]]:
    resposta = httpx.post(f"{url}/embed", json={"texts": TEXTOS}, timeout=300)
    return resposta.raise_for_status().json()["embeddings"]


def cosseno(a: list[float], b: list[float]) -> float:
    return sum(x * y for x, y in zip(a, b, strict=True)) / (
        math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    )


def main() -> int:
    if len(sys.argv) != 3:
        print(__doc__)
        return 2
    referencia, candidato = (vetores(url) for url in sys.argv[1:])
    valores = [cosseno(a, b) for a, b in zip(referencia, candidato, strict=True)]
    for texto, valor in zip(TEXTOS, valores, strict=True):
        print(f"{valor:.5f}  {texto[-60:].replace(chr(10), ' ')!r}")
    ok = min(valores) >= MINIMO
    print(f"mínimo {min(valores):.5f} (exigido {MINIMO}): {'ok' if ok else 'DIVERGE'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
