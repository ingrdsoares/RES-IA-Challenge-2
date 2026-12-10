"""Coletor do dispatcher: consulta o banco e o Redis na hora da coleta (porta interna 9101).

Sem rótulo de identificador, e-mail ou conteúdo (LGPD). Falha do banco ou do Redis vira aviso
e não derruba a coleta nem o laço de despacho.
"""

import logging
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from prometheus_client import (
    CollectorRegistry,
    Gauge,
    GCCollector,
    PlatformCollector,
    ProcessCollector,
)
from prometheus_client.core import GaugeMetricFamily
from redis import Redis
from rq import Queue, Worker
from rq.registry import FailedJobRegistry
from sqlalchemy import exists, func, select

from app.assistant.agents.models import AgentRun, AgentStep
from app.config import Settings
from app.jobs.models import Operation
from app.observabilidade.metricas import start_metrics_server
from app.reminders import service as reminders

logger = logging.getLogger(__name__)

FILA = "sd"
BRASILIA = ZoneInfo("America/Sao_Paulo")
JANELA_ERROS = timedelta(minutes=15)
# Tipos que sempre aparecem em sd_operation_oldest_queued_seconds (0 quando não há fila).
TIPOS_CONHECIDOS = ("assistant.answer", "legal.ingest", reminders.KIND)

ULTIMO_CICLO = Gauge(
    "sd_dispatcher_last_cycle_timestamp_seconds",
    "Horário (epoch) da última volta do laço de despacho.",
)


def _sem_esclarecimento():
    # Quem passou por esclarecimento espera o usuário: não é fila travada.
    return ~exists(
        select(AgentRun.id).where(AgentRun.operation_id == Operation.id, AgentRun.confirmations > 0)
    )


class ColetorFila:
    def __init__(self, factory, redis: Redis, settings: Settings):
        self._factory = factory
        self._redis = redis
        self._settings = settings

    def describe(self):
        # Sem describe, o registro chamaria collect() para ler os nomes, indo ao banco e ao Redis.
        return []

    def collect(self):
        agora = datetime.now(UTC)
        familias = []
        try:
            familias.extend(self._banco(agora))
        except Exception as exc:
            logger.warning("Falha ao coletar métricas do banco na fila: %s", type(exc).__name__)
        try:
            familias.extend(self._redis_metricas(agora))
        except Exception as exc:
            logger.warning("Falha ao coletar métricas do Redis na fila: %s", type(exc).__name__)
        return familias

    def _banco(self, agora):
        operacoes = GaugeMetricFamily(
            "sd_operations", "Operações por tipo e estado.", labels=["kind", "status"]
        )
        antigas = GaugeMetricFamily(
            "sd_operation_oldest_queued_seconds",
            "Idade em segundos da operação queued mais antiga, por tipo.",
            labels=["kind"],
        )
        erros = GaugeMetricFamily(
            "sd_agent_step_errors_recent",
            "Etapas de agente com erro nos últimos 15 minutos, por nome.",
            labels=["name"],
        )
        with self._factory() as db:
            for kind, status, total in db.execute(
                select(Operation.kind, Operation.status, func.count()).group_by(
                    Operation.kind, Operation.status
                )
            ):
                operacoes.add_metric([kind, status], total)

            mais_antigas = dict(
                db.execute(
                    select(Operation.kind, func.min(Operation.created_at))
                    .where(Operation.status == "queued", _sem_esclarecimento())
                    .group_by(Operation.kind)
                ).all()
            )
            for kind in dict.fromkeys([*TIPOS_CONHECIDOS, *mais_antigas]):
                criada = mais_antigas.get(kind)
                idade = (agora - criada).total_seconds() if criada else 0
                antigas.add_metric([kind], idade)

            janela = agora - JANELA_ERROS
            for name, total in db.execute(
                select(AgentStep.name, func.count())
                .where(
                    AgentStep.error.is_not(None),
                    func.coalesce(AgentStep.finished_at, AgentStep.started_at) > janela,
                )
                .group_by(AgentStep.name)
            ):
                erros.add_metric([name], total)
        return [operacoes, antigas, erros]

    def _redis_metricas(self, agora):
        profundidade = GaugeMetricFamily(
            "sd_queue_depth", "Tarefas esperando na fila sd.", labels=["queue"]
        )
        profundidade.add_metric([FILA], Queue(FILA, connection=self._redis).count)
        trabalhadores = GaugeMetricFamily("sd_rq_workers", "Workers RQ registrados no Redis.")
        trabalhadores.add_metric([], len(Worker.all(connection=self._redis)))
        falhas = GaugeMetricFamily("sd_rq_failed_jobs", "Tarefas no FailedJobRegistry da fila sd.")
        falhas.add_metric([], len(FailedJobRegistry(FILA, connection=self._redis)))
        dia = agora.astimezone(BRASILIA).date().isoformat()
        cota = GaugeMetricFamily(
            "sd_ai_quota_global_used", "Perguntas de IA usadas hoje no teto global."
        )
        cota.add_metric([], int(self._redis.get(f"cota_ia:{dia}:global") or 0))
        return [profundidade, trabalhadores, falhas, cota]


def iniciar(factory, redis: Redis, settings: Settings) -> None:
    """Expõe o coletor e o último ciclo na porta do dispatcher, num registro próprio."""
    registro = CollectorRegistry()
    registro.register(ULTIMO_CICLO)
    registro.register(ColetorFila(factory, redis, settings))
    ProcessCollector(registry=registro)
    PlatformCollector(registry=registro)
    GCCollector(registry=registro)
    # Porta ocupada vira aviso dentro de start_metrics_server; o despacho segue.
    start_metrics_server(settings.dispatcher_metrics_port, registro)
