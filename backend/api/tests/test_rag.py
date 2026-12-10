from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest
from app.errors import DependencyUnavailable, QueryBusy
from qdrant_client import models


def add_document(service, text="Texto de teste", vector=None):
    service.store.client.upsert(
        "knowledge_base",
        [
            models.PointStruct(
                id=1,
                vector={"dense": vector or [1.0] + [0.0] * 1023},
                payload={"text": text, "source": "Manual de teste"},
            )
        ],
    )


def test_empty_collection_does_not_use_models(service, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Empty collection must not call Ollama")

    monkeypatch.setattr(service.models, "embed_question", forbidden)
    monkeypatch.setattr(service.models, "answer", forbidden)
    response = service.query("Pergunta")
    assert response.status == "empty_knowledge_base"
    assert response.sources == []
    assert response.answer


def test_no_relevant_results_skips_generation(service, monkeypatch):
    add_document(service, vector=[0.0, 1.0] + [0.0] * 1022)

    def forbidden(*args, **kwargs):
        pytest.fail("Irrelevant context must not call generation")

    monkeypatch.setattr(service.models, "answer", forbidden)
    response = service.query("Pergunta")
    assert response.status == "insufficient_context"
    assert response.sources == []


def test_conferir_citacoes_avisa_so_quando_ligado(service, monkeypatch):
    add_document(service, "Art. 3. Regra.")
    resposta = "Vale o art. 99 da LC 123 [1]."
    monkeypatch.setattr(service.models, "answer", lambda *a, **k: resposta)
    assert service.query("Pergunta").answer == resposta
    service.settings = service.settings.model_copy(update={"conferir_citacoes": True})
    texto = service.query("Pergunta").answer
    assert texto.startswith(resposta)
    assert "art. 99 da Lei Complementar 123" in texto


def test_query_failure_releases_lock(service, monkeypatch):
    original = service.store.count

    def unavailable():
        raise DependencyUnavailable("Offline")

    monkeypatch.setattr(service.store, "count", unavailable)
    with pytest.raises(DependencyUnavailable):
        service.query("Pergunta")
    monkeypatch.setattr(service.store, "count", original)
    assert service.query("Pergunta").status == "empty_knowledge_base"


def test_concurrent_query_is_rejected_without_waiting(service, monkeypatch):
    entered, release = Event(), Event()
    original = service.store.count

    def blocked():
        entered.set()
        assert release.wait(5)
        return original()

    monkeypatch.setattr(service.store, "count", blocked)
    with ThreadPoolExecutor(max_workers=1) as executor:
        first = executor.submit(service.query, "Primeira")
        try:
            assert entered.wait(5)
            with pytest.raises(QueryBusy):
                service.query("Segunda")
        finally:
            release.set()
        assert first.result(timeout=5).status == "empty_knowledge_base"


def test_pergunta_de_caso_sem_dados_pede_esclarecimento_sem_modelos(service, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Esclarecimento não deve consultar a base nem o Ollama")

    monkeypatch.setattr(service.store, "count", forbidden)
    monkeypatch.setattr(service.models, "embed_question", forbidden)
    monkeypatch.setattr(service.models, "answer", forbidden)
    response = service.query("Minha empresa pode entrar no Simples?")
    assert response.status == "needs_clarification"
    assert response.sources == []
    assert "CNAE" in response.answer


def test_pergunta_vaga_pede_contexto_sem_consultar_a_base(service, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Pergunta vaga não deve consultar a base nem o modelo")

    add_document(service)
    assert service.query("Como funciona?").status == "answered"
    service.settings = service.settings.model_copy(update={"esclarecer_vaga": True})
    monkeypatch.setattr(service.store, "count", forbidden)
    monkeypatch.setattr(service.models, "embed_question", forbidden)
    response = service.query("Como funciona?")
    assert response.status == "needs_clarification"
    assert response.sources == []
    assert "regime" in response.answer


def test_recusa_explica_o_que_o_usuario_pode_fazer(service):
    add_document(service, vector=[0.0, 1.0] + [0.0] * 1022)
    texto = service.query("Qual o limite do MEI?").answer
    assert texto.startswith("Não há contexto suficiente na base")
    assert "detalhe" in texto


def test_filtro_com_modelo_pede_dados_antes_da_busca(service, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Pedido de dados não deve consultar a base")

    service.settings = service.settings.model_copy(update={"esclarecimento_modelo": True})
    monkeypatch.setattr(service.models, "dados_faltantes", lambda q: ["o CNAE", "a receita"])
    monkeypatch.setattr(service.store, "count", forbidden)
    response = service.query("Sou dentista, posso abrir uma empresa no Simples?")
    assert response.status == "needs_clarification"
    assert "- o CNAE" in response.answer


def test_filtro_com_modelo_desligado_ou_pergunta_geral_nao_chama_o_modelo(service, monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail("Filtro com modelo não deveria rodar")

    monkeypatch.setattr(service.models, "dados_faltantes", forbidden)
    assert service.query("Sou dentista, posso abrir uma empresa?").status != "needs_clarification"
    service.settings = service.settings.model_copy(update={"esclarecimento_modelo": True})
    assert service.query("Qual é o limite do MEI?").status != "needs_clarification"
    assert service.query("Qual é o limite de receita do MEI?").status != "needs_clarification"
