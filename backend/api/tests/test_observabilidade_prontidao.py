import threading

import httpx
import pytest
from app.config import Settings
from app.dependencies import require_account
from app.main import create_app
from app.observabilidade import prontidao
from app.observabilidade.prontidao import VerificadorLLM, resumo
from fastapi.testclient import TestClient
from prometheus_client import REGISTRY


def valor(nome, **rotulos):
    return REGISTRY.get_sample_value(nome, rotulos)


def falha(mensagem="fora do ar"):
    def estoura(*_, **__):
        raise ConnectionError(mensagem)

    return estoura


@pytest.fixture
def app_pronto(service, dependencias):
    application = create_app(service=service)
    application.dependency_overrides[require_account] = lambda: object()
    return application


def test_tudo_ok_responde_ready(app_pronto):
    with TestClient(app_pronto) as client:
        r = client.get("/ready")
    assert r.status_code == 200
    assert r.json() == {
        "status": "ready",
        "checks": {
            "postgres": "ok",
            "redis": "ok",
            "qdrant": "ok",
            "embeddings": "ok",
            "langfuse": "ok",
            "llm": "ok",
            "reranker": "disabled",
        },
    }


def test_redis_fora_responde_503_unavailable(app_pronto, dependencias):
    dependencias.redis = falha("redis fora")
    with TestClient(app_pronto) as client:
        r = client.get("/ready")
    assert r.status_code == 503
    assert r.json()["status"] == "unavailable"
    assert r.json()["checks"]["redis"] == "fail"


def test_llm_401_responde_200_degraded_sem_vazar_chave(service, dependencias, caplog):
    chave = "sk-chave-secreta-123"
    app = create_app(
        service=service,
        settings=Settings(llm_provider="google", google_api_key=chave),
    )
    app.dependency_overrides[require_account] = lambda: object()

    def resposta(request):
        return httpx.Response(401, text=f"invalid key {chave}")

    with TestClient(app) as client:
        app.state.verificador_llm = VerificadorLLM(
            cliente=httpx.Client(transport=httpx.MockTransport(resposta))
        )
        r = client.get("/ready")
    assert r.status_code == 200
    assert r.json()["status"] == "degraded"
    assert r.json()["checks"]["llm"] == "fail"
    assert "sk-" not in r.text
    assert "sk-" not in caplog.text


def test_reranker_fora_degrada_sem_derrubar(service, dependencias, monkeypatch):
    app = create_app(
        service=service,
        settings=Settings(reranker_url="http://reranker.test"),
    )
    app.dependency_overrides[require_account] = lambda: object()
    monkeypatch.setattr(prontidao.httpx, "get", falha())
    with TestClient(app) as client:
        r = client.get("/ready")
    assert r.status_code == 200
    assert r.json()["status"] == "degraded"
    assert r.json()["checks"]["reranker"] == "fail"


def test_verificador_llm_usa_cache_de_60s():
    chamadas = []

    def resposta(request):
        chamadas.append(request)
        return httpx.Response(200, json={"data": []})

    relogio = [0.0]
    verificador = VerificadorLLM(
        cliente=httpx.Client(transport=httpx.MockTransport(resposta)),
        relogio=lambda: relogio[0],
    )
    settings = Settings(llm_provider="deepseek", deepseek_api_key="chave-de-teste-123")
    assert verificador(settings) == "ok"
    relogio[0] = 59
    verificador(settings)
    assert len(chamadas) == 1
    relogio[0] = 61
    verificador(settings)
    assert len(chamadas) == 2
    assert chamadas[0].method == "GET"
    assert chamadas[0].url.path.endswith("/models")


def test_dependency_up_reflete_os_checks(app_pronto):
    with TestClient(app_pronto) as client:
        assert client.get("/ready").status_code == 200
    assert valor("sd_dependency_up", dependency="qdrant") == 1
    assert valor("sd_dependency_up", dependency="redis") == 1
    assert valor("sd_dependency_up", dependency="reranker") is None


def test_dependency_up_zera_quando_falha(app_pronto, dependencias):
    dependencias.postgres = falha("banco fora")
    with TestClient(app_pronto) as client:
        assert client.get("/ready").status_code == 503
    assert valor("sd_dependency_up", dependency="postgres") == 0


def test_resumo_aplica_as_regras():
    base = {"postgres": "ok", "redis": "ok", "qdrant": "ok", "embeddings": "ok", "langfuse": "ok"}
    assert resumo({**base, "llm": "ok", "reranker": "disabled"}) == (200, "ready")
    assert resumo({**base, "llm": "fail", "reranker": "disabled"}) == (200, "degraded")
    assert resumo({**base, "llm": "ok", "reranker": "fail"}) == (200, "degraded")
    assert resumo({**base, "embeddings": "fail", "llm": "ok"}) == (503, "unavailable")


def test_verificacao_periodica_roda_e_para(app_pronto, monkeypatch):
    chamou = threading.Event()

    def falsa(app):
        chamou.set()
        return {}

    monkeypatch.setattr(prontidao, "verificar", falsa)
    parar = prontidao.iniciar_verificacao_periodica(app_pronto, intervalo=0.01)
    assert chamou.wait(2)
    parar.set()
