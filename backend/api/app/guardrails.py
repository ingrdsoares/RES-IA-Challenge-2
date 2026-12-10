"""Guardrails sobre o texto da resposta: recusa e pedido de dados viram status explícitos."""

import re

# Sem fonte que sustente a resposta: diz isso e o que o usuário pode fazer, sem inventar.
SEM_RESPOSTA = (
    "Não há contexto suficiente na base para fundamentar uma resposta à pergunta, "
    "e prefiro não arriscar uma resposta sem fonte. Se puder, detalhe o tema, o regime da empresa "
    "(MEI, Simples Nacional) e a sua situação. Se o assunto for fora de MEI e Simples Nacional, "
    "procure um contador (CRC)."
)

_RECUSA = re.compile(
    r"^(?:(os|as) (documentos|trechos|fontes|informações)[^.]{0,80}"
    r"(não (tratam|trata|contêm|contém|fornecem|abordam|mencionam)|não há)"
    r"|não posso responder( a essa pergunta| a esta pergunta)? com base (apenas )?n"
    r"|não há,? nos documentos fornecidos,? resposta)",
    re.IGNORECASE,
)
# Citação ou ressalva na primeira frase: resposta parcial, não recusa.
_PARCIAL = re.compile(r"\[\d|especificamente|diretamente|de forma (direta|expressa)", re.IGNORECASE)
_FIM_FRASE = re.compile(r"\n|(?<=[.!?])\s+(?=[A-ZÀ-Ú*-])")
_DADOS = re.compile(
    r"(que você não informou|você não informou|forneça (esses|os) dados|informe,? por favor)",
    re.IGNORECASE,
)


def e_recusa(resposta: str) -> bool:
    """Resposta cuja primeira frase declara que a base não cobre o assunto.

    Vale a primeira frase, não o tamanho: o DeepSeek recusa e depois lista o que os documentos
    trazem, em 500 a 1700 caracteres.
    """
    # ponytail: heurística de frase inicial; trocar por saída estruturada do modelo se errar muito.
    primeira = _FIM_FRASE.split(resposta.strip(), maxsplit=1)[0]
    return bool(_RECUSA.search(primeira)) and not _PARCIAL.search(primeira)


def pede_dados(resposta: str) -> bool:
    """Resposta que pede ao usuário os dados que faltam em vez de responder."""
    return bool(_DADOS.search(resposta))
