from types import SimpleNamespace
from unittest.mock import MagicMock

import httpx
import pytest
from app.config import Settings
from app.dependencies import require_account
from app.errors import DependencyTimeout, DependencyUnavailable, dependency_errors
from app.main import create_app
from app.rate_limit import RateLimiter, debitar_cota_ia
from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.testclient import TestClient
from prometheus_client import REGISTRY


def valor(nome, **rotulos):
    return REGISTRY.get_sample_value(nome, rotulos) or 0.0


def app_com_servico(service):
    application = create_app(service=service)
    application.dependency_overrides[require_account] = lambda: object()
    return application


def test_timeout_do_qdrant_conta_dependencia_e_tipo(service, monkeypatch):
    def search(*args, **kwargs):
        with dependency_errors("Qdrant", "qdrant"):
            raise httpx.ReadTimeout("tempo esgotado")

    monkeypatch.setattr(service.store, "count", lambda: 1)
    monkeypatch.setattr(service.store, "search", search)
    rotulos = {"dependency": "qdrant", "kind": "timeout"}
    antes = valor("sd_dependency_errors_total", **rotulos)
    with TestClient(app_com_servico(service)) as client:
        response = client.post("/rag/query", json={"question": "Pergunta"})
    assert response.status_code == 504
    assert valor("sd_dependency_errors_total", **rotulos) == antes + 1


def test_dependency_errors_marca_a_dependencia():
    with pytest.raises(DependencyUnavailable) as erro:
        with dependency_errors("Qdrant", "qdrant"):
            raise httpx.ConnectError("x")
    assert erro.value.dependency == "qdrant"


def test_rag_query_conta_por_status(service):
    antes = valor("sd_rag_queries_total", status="empty_knowledge_base")
    antes_duracao = valor("sd_rag_query_duration_seconds_count", status="empty_knowledge_base")
    with TestClient(app_com_servico(service)) as client:
        response = client.post("/rag/query", json={"question": "Como funciona?"})
    assert response.json()["status"] == "empty_knowledge_base"
    assert valor("sd_rag_queries_total", status="empty_knowledge_base") == antes + 1
    depois = valor("sd_rag_query_duration_seconds_count", status="empty_knowledge_base")
    assert depois == antes_duracao + 1


def test_429_conta_por_namespace():
    app = FastAPI()
    app.state.settings = MagicMock(rate_limit_enabled=True)
    redis = MagicMock()
    redis.eval.side_effect = [[1, 59], [2, 58]]
    app.state.redis = redis

    @app.get("/limitada")
    def limitada(request: Request, response: Response):
        RateLimiter(requests_limit=1, namespace="general")(request, response)
        return {"ok": True}

    antes = valor("sd_rate_limited_total", namespace="general")
    with TestClient(app) as client:
        assert client.get("/limitada").status_code == 200
        assert client.get("/limitada").status_code == 429
    assert valor("sd_rate_limited_total", namespace="general") == antes + 1


def test_cota_esgotada_conta_escopo():
    redis = MagicMock()
    redis.eval.return_value = 2  # estourou a cota global
    request = SimpleNamespace(
        app=SimpleNamespace(
            state=SimpleNamespace(
                settings=Settings(rate_limit_enabled=True), redis=redis
            )
        )
    )
    antes = valor("sd_ai_quota_rejections_total", scope="global")
    with pytest.raises(HTTPException) as erro:
        debitar_cota_ia(request, SimpleNamespace(id="conta-teste"))
    assert erro.value.status_code == 429
    assert valor("sd_ai_quota_rejections_total", scope="global") == antes + 1
