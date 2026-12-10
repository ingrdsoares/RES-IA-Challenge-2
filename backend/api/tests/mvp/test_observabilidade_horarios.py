from uuid import UUID

import pytest
from sqlalchemy import text
from test_access import csrf
from test_agent_runs import seed_run
from test_conversations import conversation

PROIBIDAS = {
    "account_id",
    "owner_id",
    "company_id",
    "conversation_id",
    "request_id",
    "payload",
    "result",
    "context",
    "usage",
}


@pytest.fixture
def factory(client):
    return client.app.state.db_factory


@pytest.fixture
def views(factory):
    from app.observabilidade.views import criar_views

    with factory.begin() as db:
        criar_views(db.connection())
    yield
    # Sem isto, o drop_all do próximo teste falha: as views dependem das tabelas.
    with factory.begin() as db:
        db.execute(text("DROP SCHEMA IF EXISTS observabilidade CASCADE"))


def test_execute_grava_inicio_uma_vez_e_fim_no_estado_final(factory):
    from app.jobs.models import Operation
    from app.jobs.service import enqueue
    from app.jobs.worker import execute

    with factory() as db:
        operation = enqueue(db, "test", None, None, "horario-retry", {})
        db.commit()
        operation_id = operation.id

    chamadas = []

    def falha_uma_vez(db, operation):
        chamadas.append(1)
        if len(chamadas) == 1:
            raise RuntimeError("falha transitória")
        return {}

    execute(factory, operation_id, {"test": falha_uma_vez})
    with factory() as db:
        primeiro = db.get(Operation, operation_id)
        assert primeiro.status == "queued"
        assert primeiro.started_at is not None
        assert primeiro.finished_at is None
        inicio = primeiro.started_at

    execute(factory, operation_id, {"test": falha_uma_vez})
    with factory() as db:
        operation = db.get(Operation, operation_id)
        assert operation.status == "succeeded"
        assert operation.started_at == inicio
        assert operation.finished_at is not None


def test_awaiting_data_nao_grava_fim(client):
    from app.assistant.agents.executor import execute_run
    from app.jobs.models import Operation

    class PlanoComPendencia:
        def generate(self, role, schema, payload, timeout, output_tokens):
            assert role == "plan"
            return schema(intent="calculation", agents=["fiscal"], missing_fields=["revenue"]), {}

    _, chat = conversation(client)
    receipt = client.post(
        "/conversas/" + chat["id"] + "/mensagens",
        json={"text": "Quanto devo em 2026-10?"},
        headers={**csrf(client), "Idempotency-Key": "horario-await"},
    ).json()
    assert receipt["status"] == "queued"

    factory = client.app.state.db_factory
    operation_id = UUID(receipt["operation_id"])
    execute_run(
        factory, operation_id, model=PlanoComPendencia(), settings=client.app.state.settings
    )
    with factory() as db:
        operation = db.get(Operation, operation_id)
        assert operation.status == "awaiting_data"
        assert operation.started_at is not None
        assert operation.finished_at is None


def test_etapa_grava_inicio_na_primeira_tentativa_e_fim_ao_concluir(client):
    from app.assistant.agents.checkpoints import claim_step, fail_step, finish_step
    from app.assistant.agents.models import AgentStep

    factory = client.app.state.db_factory
    run_id, _ = seed_run(client)

    primeira = claim_step(factory, run_id, "plan", 0, {"question": "MEI"})
    with factory() as db:
        step = db.get(AgentStep, primeira.id)
        inicio = step.started_at
        assert inicio is not None
        assert step.finished_at is None

    fail_step(factory, primeira.id, primeira.token, "dependency_unavailable", True)
    segunda = claim_step(factory, run_id, "plan", 0, {"question": "MEI"})
    finish_step(factory, segunda.id, segunda.token, {"intent": "legal"}, {})
    with factory() as db:
        step = db.get(AgentStep, segunda.id)
        assert step.started_at == inicio
        assert step.finished_at is not None

    terceira = claim_step(factory, run_id, "fiscal", 0, {"question": "MEI"})
    fail_step(factory, terceira.id, terceira.token, "invalid_agent_result", False)
    with factory() as db:
        step = db.get(AgentStep, terceira.id)
        assert step.status == "failed"
        assert step.started_at is not None
        assert step.finished_at is not None


def test_views_nao_tem_colunas_identificadoras(factory, views):
    from app.observabilidade.views import VIEWS

    with factory() as db:
        colunas = db.execute(
            text(
                "SELECT table_name, column_name FROM information_schema.columns "
                "WHERE table_schema = 'observabilidade'"
            )
        ).all()
    nomes_de_views = {f"observabilidade.{view}" for view, _ in colunas}
    assert nomes_de_views == set(VIEWS)
    assert not {coluna for _, coluna in colunas} & PROIBIDAS


def test_views_aceitam_linhas_antigas_com_horario_nulo(factory, views):
    from app.jobs.models import Operation
    from app.jobs.service import enqueue

    with factory() as db:
        operation = enqueue(db, "test", None, None, "horario-antigo", {})
        db.commit()
        operation_id = operation.id
    with factory() as db:
        db.execute(
            text("UPDATE operations SET started_at = NULL WHERE id = :id"), {"id": operation_id}
        )
        db.commit()
    with factory() as db:
        linhas = db.execute(
            text(
                "SELECT kind, started_at, finished_at, com_esclarecimento FROM observabilidade.operacoes"
            )
        ).all()
        assert len(linhas) == 1
        assert linhas[0].started_at is None
        assert linhas[0].com_esclarecimento is False
        assert db.get(Operation, operation_id) is not None


def test_operacoes_marca_esclarecimento_sem_expor_ids(client, factory, views):
    from app.assistant.agents.models import AgentRun
    from app.jobs.models import Operation

    run_id, operation_id = seed_run(client)
    with factory.begin() as db:
        db.get(AgentRun, run_id).confirmations = 1
    with factory() as db:
        operacao = db.get(Operation, operation_id)
        assert operacao.status == "queued"
        resultado = db.execute(
            text("SELECT com_esclarecimento FROM observabilidade.operacoes")
        ).scalar_one()
    assert resultado is True
