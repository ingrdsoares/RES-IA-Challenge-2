from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

import pytest
from test_agent_runs import seed_run

BRASILIA = ZoneInfo("America/Sao_Paulo")


@pytest.fixture
def factory(client):
    return client.app.state.db_factory


@pytest.fixture
def redis(client):
    return client.app.state.redis


def coletor(factory, redis, client):
    from app.observabilidade.coletor_fila import ColetorFila

    return ColetorFila(factory, redis, client.app.state.settings)


def amostras(coletor, nome):
    return {
        tuple(sorted(amostra.labels.items())): amostra.value
        for familia in coletor.collect()
        if familia.name == nome
        for amostra in familia.samples
    }


def enfileirar(factory, key, kind="test", created_at=None):
    from app.jobs.service import enqueue

    with factory() as db:
        operation = enqueue(db, kind, None, None, key, {})
        if created_at is not None:
            operation.created_at = created_at
        db.commit()
        return operation.id


def test_conta_operacoes_por_tipo_e_estado(client, factory, redis):
    from app.jobs.models import Operation

    enfileirar(factory, "contagem-1")
    concluida = enfileirar(factory, "contagem-2")
    with factory.begin() as db:
        db.get(Operation, concluida).status = "succeeded"

    valores = amostras(coletor(factory, redis, client), "sd_operations")
    assert valores[(("kind", "test"), ("status", "queued"))] == 1
    assert valores[(("kind", "test"), ("status", "succeeded"))] == 1


def test_mais_antiga_ignora_quem_passou_por_esclarecimento(client, factory, redis):
    from app.assistant.agents.models import AgentRun

    agora = datetime.now(UTC)
    from app.jobs.models import Operation

    run_id, operacao_esclarecida = seed_run(client)
    with factory.begin() as db:
        db.get(Operation, operacao_esclarecida).created_at = agora - timedelta(minutes=20)
        db.get(AgentRun, run_id).confirmations = 1
    enfileirar(factory, "fila-recente", created_at=agora - timedelta(minutes=2))

    valores = amostras(coletor(factory, redis, client), "sd_operation_oldest_queued_seconds")
    assert valores[(("kind", "test"),)] == pytest.approx(120, abs=5)
    assert valores[(("kind", "assistant.answer"),)] == 0


def test_cota_global_le_a_chave_do_dia_em_brasilia(client, factory, redis):
    hoje = datetime.now(BRASILIA).date().isoformat()
    ontem = (datetime.now(BRASILIA).date() - timedelta(days=1)).isoformat()
    redis.set(f"cota_ia:{ontem}:global", 99)
    redis.set(f"cota_ia:{hoje}:global", 37)

    valores = amostras(coletor(factory, redis, client), "sd_ai_quota_global_used")
    assert valores == {(): 37}


def test_redis_fora_mantem_metricas_do_banco(client, factory):
    from app.observabilidade.coletor_fila import ColetorFila
    from redis import Redis

    enfileirar(factory, "redis-fora")
    redis_morto = Redis.from_url("redis://127.0.0.1:1", socket_connect_timeout=0.5)
    nomes = {m.name for m in ColetorFila(factory, redis_morto, client.app.state.settings).collect()}
    assert "sd_operations" in nomes
    assert "sd_operation_oldest_queued_seconds" in nomes
    assert "sd_rq_workers" not in nomes
    assert "sd_rq_failed_jobs" not in nomes
    assert "sd_queue_depth" not in nomes


def test_erros_recentes_de_etapa(client, factory, redis):
    from app.assistant.agents.models import AgentStep

    agora = datetime.now(UTC)
    run_id, _ = seed_run(client)
    with factory.begin() as db:
        db.add(
            AgentStep(
                run_id=run_id,
                revision=0,
                name="plan",
                input_hash="a" * 64,
                error="invalid_agent_result",
                finished_at=agora - timedelta(minutes=1),
            )
        )
        db.add(
            AgentStep(
                run_id=run_id,
                revision=0,
                name="fiscal",
                input_hash="b" * 64,
                error="invalid_agent_result",
                finished_at=agora - timedelta(minutes=30),
            )
        )
        db.add(
            AgentStep(
                run_id=run_id,
                revision=0,
                name="synthesis",
                input_hash="c" * 64,
                error=None,
                finished_at=agora,
            )
        )

    valores = amostras(coletor(factory, redis, client), "sd_agent_step_errors_recent")
    assert valores == {(("name", "plan"),): 1}


def test_fila_e_workers_do_redis(client, factory, redis):
    from rq import Queue, Worker

    enfileirar(factory, "fila-redis")
    Queue("sd", connection=redis).enqueue("app.jobs.worker.run_operation", "x")
    Worker(["sd"], connection=redis).register_birth()

    coletor_ = coletor(factory, redis, client)
    assert amostras(coletor_, "sd_queue_depth") == {(("queue", "sd"),): 1}
    assert amostras(coletor_, "sd_rq_workers") == {(): 1}
    assert amostras(coletor_, "sd_rq_failed_jobs") == {(): 0}
