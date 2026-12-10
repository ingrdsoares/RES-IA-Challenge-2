import re
import socket
from uuid import uuid4

import pytest
from app.main import create_app
from app.observabilidade import metricas
from fastapi.testclient import TestClient
from prometheus_client import REGISTRY, generate_latest


def valor(nome, **rotulos):
    return REGISTRY.get_sample_value(nome, rotulos) or 0.0


@pytest.fixture
def client_com_metricas(service, monkeypatch):
    monkeypatch.setenv("METRICS_ENABLED", "false")
    app = create_app(service=service)

    def estoura():
        raise RuntimeError("falha de teste")

    app.get("/teste-erro-interno")(estoura)
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


def test_rota_com_parametro_usa_o_modelo(client_com_metricas):
    client_com_metricas.get(f"/operacoes/{uuid4()}")
    texto = generate_latest(REGISTRY).decode()
    assert 'route="/operacoes/{operation_id}"' in texto
    assert not re.search(r"[0-9a-f]{8}-[0-9a-f]{4}-", texto)


def test_caminho_inexistente_vira_unmatched(client_com_metricas):
    rotulos = {"method": "GET", "route": "unmatched", "status_class": "4xx"}
    antes = valor("sd_http_requests_total", **rotulos)
    client_com_metricas.get("/wp-admin/setup.php")
    assert valor("sd_http_requests_total", **rotulos) == antes + 1


def test_5xx_conta_na_classe_certa(client_com_metricas):
    rotulos = {"method": "GET", "route": "/teste-erro-interno", "status_class": "5xx"}
    antes = valor("sd_http_requests_total", **rotulos)
    antes_duracao = valor(
        "sd_http_request_duration_seconds_count", method="GET", route="/teste-erro-interno"
    )
    assert client_com_metricas.get("/teste-erro-interno").status_code == 500
    assert valor("sd_http_requests_total", **rotulos) == antes + 1
    depois = valor(
        "sd_http_request_duration_seconds_count", method="GET", route="/teste-erro-interno"
    )
    assert depois == antes_duracao + 1


def test_falha_da_metrica_nao_derruba_a_requisicao(client_com_metricas, monkeypatch):
    def explode(*args, **kwargs):
        raise RuntimeError("métrica quebrada")

    monkeypatch.setattr(metricas.HTTP_REQUESTS, "labels", explode)
    assert client_com_metricas.get("/health").status_code == 200


def test_porta_ocupada_nao_impede_a_api(caplog):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        s.listen()
        assert metricas.start_metrics_server(s.getsockname()[1]) is False
    assert "porta" in caplog.text.lower()


def test_build_info_tem_versao_e_ambiente(client_com_metricas):
    client_com_metricas.get("/health")
    texto = generate_latest(REGISTRY).decode()
    assert re.search(
        r'sd_build_info\{commit="[^"]*",environment="[^"]*",version="[^"]*"\} 1\.0', texto
    )
