from unittest.mock import MagicMock

from app.main import create_app
from app.rate_limit import RateLimiter
from fastapi import FastAPI, Request, Response
from fastapi.testclient import TestClient


def test_security_headers_present():
    app = create_app()
    with TestClient(app) as client:
        r = client.get("/health")
        assert r.status_code == 200
        assert r.headers.get("x-content-type-options") == "nosniff"
        assert r.headers.get("x-frame-options") == "DENY"
        assert r.headers.get("referrer-policy") == "strict-origin-when-cross-origin"
        assert "content-security-policy" in r.headers
        assert "permissions-policy" in r.headers
        assert len(r.headers["X-Request-ID"]) > 10
        custom_id = "custom-trace-id-12345"
        response = client.get("/health", headers={"X-Request-ID": custom_id})
        assert response.status_code == 200
        assert response.headers["X-Request-ID"] == custom_id


def test_rate_limiter_allows_under_limit():
    app = FastAPI()
    limiter = RateLimiter(requests_limit=5, window_seconds=60, namespace="test")

    # Mock do Redis
    mock_redis = MagicMock()
    mock_redis.eval.return_value = [1, 59]  # 1st request, 59s TTL
    app.state.redis = mock_redis
    app.state.settings = MagicMock(rate_limit_enabled=True)

    @app.get("/test-endpoint")
    def endpoint(request: Request, response: Response):
        limiter(request, response)
        return {"ok": True}

    client = TestClient(app)
    r = client.get("/test-endpoint")
    assert r.status_code == 200
    assert r.headers.get("x-ratelimit-limit") == "5"
    assert r.headers.get("x-ratelimit-remaining") == "4"


def test_rate_limiter_blocks_when_exceeded():
    app = FastAPI()
    limiter = RateLimiter(requests_limit=2, window_seconds=60, namespace="test_block")

    mock_redis = MagicMock()
    mock_redis.eval.return_value = [3, 45]  # 3rd request, limit is 2
    app.state.redis = mock_redis
    app.state.settings = MagicMock(rate_limit_enabled=True)

    @app.get("/test-blocked")
    def endpoint(request: Request, response: Response):
        limiter(request, response)
        return {"ok": True}

    client = TestClient(app)
    r = client.get("/test-blocked")
    assert r.status_code == 429
    assert "retry-after" in r.headers
    data = r.json()
    assert "detail" in data
    assert data["detail"]["code"] == "rate_limit_exceeded"


def test_identificador_ignora_x_forwarded_for_e_cookie_nao_validado():
    # O IP real chega em request.client pelo uvicorn (--forwarded-allow-ips); o cabeçalho cru é forjável.
    from app.rate_limit import get_client_identifier
    from starlette.requests import Request as StarletteRequest

    app = MagicMock()
    app.state.db_factory.return_value.__enter__.return_value.get.return_value = None

    def pedido(headers):
        return StarletteRequest(
            {"type": "http", "headers": headers, "client": ("203.0.113.9", 1234), "app": app}
        )

    assert get_client_identifier(pedido([(b"x-forwarded-for", b"1.2.3.4")])) == "ip_203.0.113.9"
    # Cookie que não é sessão válida cai no IP: o cliente não escolhe o próprio contador.
    forjado = pedido([(b"cookie", b"sd_session=inventado")])
    assert get_client_identifier(forjado) == "ip_203.0.113.9"


def test_limite_geral_vale_para_qualquer_rota():
    app = create_app()  # sem lifespan: o Redis e as configurações vêm do teste
    app.state.redis = MagicMock()
    app.state.redis.eval.return_value = [121, 30]
    app.state.settings = MagicMock(rate_limit_enabled=True, rate_limit_requests_per_minute=120)
    client = TestClient(app)
    assert client.get("/version").status_code == 429
    assert client.get("/health").status_code == 429
