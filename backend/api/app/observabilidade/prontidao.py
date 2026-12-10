"""Prontidão por dependência: o /ready detalhado e o sd_dependency_up."""

import logging
import threading
import time
from collections.abc import Callable

import httpx
from fastapi import FastAPI
from sqlalchemy import text

from app.config import Settings
from app.observabilidade.metricas import DEPENDENCY_UP, safe

logger = logging.getLogger(__name__)

OBRIGATORIAS = ("postgres", "redis", "qdrant", "embeddings", "langfuse")
INFORMATIVAS = ("llm", "reranker")
TIMEOUT_LLM = 10.0
CACHE_LLM = 60.0


class VerificadorLLM:
    """LLM na nuvem: GET {base_url}/models, sem gerar texto. O resultado vale 60 s."""

    def __init__(
        self,
        cliente: httpx.Client | None = None,
        relogio: Callable[[], float] = time.monotonic,
    ):
        self._cliente = cliente or httpx.Client(timeout=TIMEOUT_LLM)
        self._relogio = relogio
        self._cache: tuple[tuple[str, str], float, str] | None = None

    def __call__(self, settings: Settings) -> str:
        provedor = settings.llm_provider
        chave = (provedor, str(getattr(settings, f"{provedor}_base_url")))
        agora = self._relogio()
        if self._cache and self._cache[0] == chave and agora - self._cache[1] < CACHE_LLM:
            return self._cache[2]
        resultado = self._consultar(settings)
        self._cache = (chave, agora, resultado)
        return resultado

    def _consultar(self, settings: Settings) -> str:
        provedor = settings.llm_provider
        base = getattr(settings, f"{provedor}_base_url").rstrip("/")
        segredo = getattr(settings, f"{provedor}_api_key").get_secret_value()
        try:
            resposta = self._cliente.get(
                base + "/models", headers={"Authorization": f"Bearer {segredo}"}
            )
        except Exception as exc:
            # Só o tipo: a mensagem de erro pode trazer detalhes da conexão.
            logger.warning("LLM na nuvem inacessível na verificação: %s", type(exc).__name__)
            return "fail"
        if resposta.status_code != 200:
            # Sem o corpo: o provedor pode ecoar a chave ou o pedido.
            logger.warning("LLM na nuvem respondeu HTTP %s na verificação.", resposta.status_code)
            return "fail"
        return "ok"


def _executar(fn: Callable[..., object], *args) -> str:
    try:
        fn(*args)
        return "ok"
    except Exception as exc:
        logger.warning("Verificação de dependência falhou: %s", type(exc).__name__)
        return "fail"


def _postgres(app: FastAPI) -> None:
    with app.state.db_factory() as db:
        db.execute(text("SELECT 1"))


def _redis(app: FastAPI) -> None:
    if not app.state.redis.ping():
        raise ConnectionError("Redis não respondeu ao ping")


def _reranker(settings: Settings) -> None:
    httpx.get(
        str(settings.reranker_url).rstrip("/") + "/health",
        timeout=settings.reranker_timeout,
    ).raise_for_status()


def _atualizar(dependencia: str, valor: str) -> None:
    if valor == "disabled":
        # Desligada não é falha: sem série, e a que existia some.
        def remover():
            try:
                DEPENDENCY_UP.remove(dependencia)
            except KeyError:
                pass

        safe(remover)
    else:
        safe(lambda: DEPENDENCY_UP.labels(dependency=dependencia).set(1 if valor == "ok" else 0))


def verificar(app: FastAPI) -> dict[str, str]:
    """Roda cada check, atualiza sd_dependency_up e devolve os resultados."""
    settings = app.state.settings
    rag = app.state.rag
    checks = {
        "postgres": _executar(_postgres, app),
        "redis": _executar(_redis, app),
        "qdrant": _executar(rag.store.ensure_collection),
    }
    modelos = _executar(rag.models.check_models)
    checks["embeddings"] = modelos
    checks["langfuse"] = _executar(rag.check_prompts)
    if settings.llm_provider == "ollama":
        # Com Ollama, o modelo de geração já foi checado junto com os de embeddings.
        checks["llm"] = modelos
    else:
        verificador = getattr(app.state, "verificador_llm", None)
        if verificador is None:
            verificador = VerificadorLLM()
        checks["llm"] = verificador(settings)
    checks["reranker"] = _executar(_reranker, settings) if settings.reranker_url else "disabled"
    for dependencia, valor in checks.items():
        _atualizar(dependencia, valor)
    return checks


def resumo(checks: dict[str, str]) -> tuple[int, str]:
    if any(checks.get(nome) != "ok" for nome in OBRIGATORIAS):
        return 503, "unavailable"
    if any(checks.get(nome) == "fail" for nome in INFORMATIVAS):
        return 200, "degraded"
    return 200, "ready"


def iniciar_verificacao_periodica(app: FastAPI, intervalo: float = 30) -> threading.Event:
    """Thread daemon que chama verificar() a cada `intervalo` s. Set() no Event a encerra."""
    parar = threading.Event()

    def laco():
        while True:
            try:
                verificar(app)
            except Exception as exc:
                logger.warning(
                    "Verificação periódica de dependências falhou: %s", type(exc).__name__
                )
            if parar.wait(intervalo):
                return

    threading.Thread(target=laco, name="verificacao-dependencias", daemon=True).start()
    return parar
