"""Logs em JSON numa linha por evento, com request_id e sanitização LGPD (E9)."""

import json
import logging
import sys
from contextvars import ContextVar
from datetime import UTC, datetime

from app.sanitizer import LGPDSanitizingFormatter, sanitize_text

# Preenchido pelo middleware da API; worker e dispatcher deixam vazio.
REQUEST_ID: ContextVar[str | None] = ContextVar("request_id", default=None)


class JsonFormatter(LGPDSanitizingFormatter):
    def __init__(self, servico: str):
        super().__init__()
        self.servico = servico

    def format(self, record: logging.LogRecord) -> str:
        # O pai sanitiza record.msg e os argumentos in place; o texto gerado aqui é descartado.
        super().format(record)
        entrada = {
            "ts": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "nivel": record.levelname,
            "servico": self.servico,
            "logger": record.name,
            "mensagem": record.getMessage(),
        }
        request_id = REQUEST_ID.get()
        if request_id:
            entrada["request_id"] = request_id
        if record.exc_info:
            # O traceback pode trazer dado do erro (ex.: CPF na mensagem de exceção).
            entrada["excecao"] = sanitize_text(self.formatException(record.exc_info))
        return json.dumps(entrada, ensure_ascii=False)


class ManipuladorJson(logging.StreamHandler):
    """Escreve no stdout vigente no momento de cada registro, não no capturado na criação."""

    def __init__(self, servico: str):
        super().__init__(sys.stdout)
        self.setFormatter(JsonFormatter(servico))

    @property
    def stream(self):
        return sys.stdout

    @stream.setter
    def stream(self, _valor):
        pass


def configurar_logs(servico: str, nivel: str = "INFO") -> None:
    """Troca o manipulador JSON do processo; outros manipuladores (ex.: do pytest) ficam."""
    raiz = logging.getLogger()
    for existente in list(raiz.handlers):
        if isinstance(existente, ManipuladorJson):
            raiz.removeHandler(existente)
    raiz.addHandler(ManipuladorJson(servico))
    raiz.setLevel(nivel)
