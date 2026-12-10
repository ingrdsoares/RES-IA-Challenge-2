"""Métricas Prometheus da API. Rótulos sem identificadores, e-mail ou conteúdo (LGPD)."""

import logging
import socket
import time
from collections.abc import Callable

from fastapi import Request, Response
from prometheus_client import (
    REGISTRY,
    CollectorRegistry,
    Counter,
    Gauge,
    Histogram,
    start_http_server,
)

from app.errors import (
    CollectionIncompatible,
    DependencyTimeout,
    DependencyUnavailable,
    QueryBusy,
)
from app.prompt_management import PromptUnavailable

logger = logging.getLogger(__name__)

BUCKETS_DURACAO = (0.05, 0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60, 120)
# Método fora desta lista vira "OUTRO": o cliente escolhe o texto e o rótulo não pode crescer sem limite.
METODOS = {"GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS"}

HTTP_REQUESTS = Counter(
    "sd_http_requests_total",
    "Requisições HTTP atendidas pela API.",
    ["method", "route", "status_class"],
)
HTTP_DURATION = Histogram(
    "sd_http_request_duration_seconds",
    "Duração das requisições HTTP.",
    ["method", "route"],
    buckets=BUCKETS_DURACAO,
)
HTTP_IN_PROGRESS = Gauge("sd_http_requests_in_progress", "Requisições HTTP em andamento.")
DEPENDENCY_UP = Gauge(
    "sd_dependency_up",
    "Dependência saudável no último /ready (1 ok, 0 falha; sem série se desligada).",
    ["dependency"],
)
DEPENDENCY_ERRORS = Counter(
    "sd_dependency_errors_total",
    "Falhas de dependências que chegaram a uma rota.",
    ["dependency", "kind"],
)
RATE_LIMITED = Counter(
    "sd_rate_limited_total",
    "Requisições recusadas pelo limite de taxa.",
    ["namespace"],
)
AI_QUOTA_REJECTIONS = Counter(
    "sd_ai_quota_rejections_total",
    "Perguntas recusadas pela cota diária de IA.",
    ["scope"],
)
RAG_QUERIES = Counter(
    "sd_rag_queries_total",
    "Consultas ao RAG por status final.",
    ["status"],
)
RAG_DURATION = Histogram(
    "sd_rag_query_duration_seconds",
    "Duração das consultas ao RAG.",
    ["status"],
    buckets=BUCKETS_DURACAO,
)
BUILD_INFO = Gauge(
    "sd_build_info",
    "Versão, commit e ambiente em execução.",
    ["version", "commit", "environment"],
)


def safe(fn: Callable[[], None]) -> None:
    """Executa uma atualização de métrica; falha nela vira aviso e nunca quebra a requisição."""
    try:
        fn()
    except Exception as exc:
        logger.warning("Falha ao atualizar métrica: %s", type(exc).__name__)


def error_kind(exc: DependencyUnavailable) -> str:
    if isinstance(exc, DependencyTimeout):
        return "timeout"
    if isinstance(exc, CollectionIncompatible):
        return "incompatible"
    if isinstance(exc, QueryBusy):
        return "busy"
    if isinstance(exc, PromptUnavailable):
        return "prompt"
    return "unavailable"


def route_label(request: Request) -> str:
    rota = request.scope.get("route")
    return getattr(rota, "path", None) or "unmatched"


def start_metrics_server(port: int, registry: CollectorRegistry = REGISTRY) -> bool:
    try:
        # Sonda sem SO_REUSEADDR: no macOS, um bind no curinga passa por cima de uma porta já
        # escutada em 127.0.0.1; sem a sonda, o servidor subiria e a porta ocupada passaria batida.
        with socket.socket() as sonda:
            sonda.bind(("0.0.0.0", port))
        start_http_server(port, addr="0.0.0.0", registry=registry)
    except OSError:
        logger.warning(
            "Porta %s de métricas indisponível; a API segue sem exportar métricas.", port
        )
        return False
    return True


def _rota_segura(request: Request) -> str:
    try:
        return route_label(request)
    except Exception as exc:
        logger.warning("Falha ao identificar a rota para métricas: %s", type(exc).__name__)
        return "unmatched"


async def metrics_middleware(request: Request, call_next) -> Response:
    inicio = time.perf_counter()
    metodo = request.method if request.method in METODOS else "OUTRO"
    status = 500  # exceção não tratada conta como 5xx e é relançada
    safe(HTTP_IN_PROGRESS.inc)
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    finally:
        duracao = time.perf_counter() - inicio
        rota = _rota_segura(request)
        classe = f"{status // 100}xx"
        safe(lambda: HTTP_REQUESTS.labels(metodo, rota, classe).inc())
        safe(lambda: HTTP_DURATION.labels(metodo, rota).observe(duracao))
        safe(HTTP_IN_PROGRESS.dec)
