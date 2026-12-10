import logging
import time
from datetime import UTC, datetime, timedelta
from zoneinfo import ZoneInfo

from fastapi import Depends, HTTPException, Request, Response
from redis.exceptions import RedisError
from sqlalchemy.exc import SQLAlchemyError

from app.access.models import Account, AuthSession
from app.dependencies import require_account
from app.observabilidade.metricas import AI_QUOTA_REJECTIONS, RATE_LIMITED, safe
from app.security import digest

logger = logging.getLogger(__name__)

# Script Lua atomico para incremento com janela de tempo fixa
LUA_RATE_LIMIT = """
local key = KEYS[1]
local limit = tonumber(ARGV[1])
local window = tonumber(ARGV[2])

local current = redis.call('INCR', key)
if current == 1 then
    redis.call('EXPIRE', key, window)
end
local ttl = redis.call('TTL', key)
if ttl == -1 then
    redis.call('EXPIRE', key, window)
    ttl = window
end

return {current, ttl}
"""


def get_client_identifier(request: Request) -> str:
    """Identifica o cliente pela conta da sessão validada no banco ou, sem ela, pelo IP.

    O cookie só vale depois de conferido: senão quem manda um sd_session inventado a cada
    requisição ganharia um contador novo a cada vez e nunca bateria no limite do IP.
    O IP vem de request.client: o uvicorn só aceita o X-Forwarded-For dos proxies da rede
    interna (--forwarded-allow-ips no Dockerfile). Ler o cabeçalho aqui permitiria forjá-lo.
    """
    token = request.cookies.get("sd_session")
    if token:
        try:
            with request.app.state.db_factory() as db:
                session = db.get(AuthSession, digest(token))
        except SQLAlchemyError as e:
            logger.warning("Falha ao validar a sessão no rate limiting: %s", e)
            session = None
        if session is not None and session.expires_at > datetime.now(UTC):
            return f"acc_{session.account_id}"
    return f"ip_{request.client.host if request.client else 'unknown'}"


class RateLimiter:
    """Dependency do FastAPI para aplicacao de Rate Limit via Redis."""

    def __init__(
        self,
        requests_limit: int | None = None,
        window_seconds: int = 60,
        namespace: str = "general",
    ):
        self.requests_limit = requests_limit
        self.window_seconds = window_seconds
        self.namespace = namespace

    def __call__(self, request: Request, response: Response = None):
        settings = getattr(request.app.state, "settings", None)
        if settings and not getattr(settings, "rate_limit_enabled", True):
            return

        # Determina o limite da rota (especifico ou padrao das configuracoes)
        limit = self.requests_limit
        if limit is None and settings:
            if self.namespace == "ai_rag":
                limit = getattr(settings, "rate_limit_ai_per_minute", 20)
            else:
                limit = getattr(settings, "rate_limit_requests_per_minute", 120)

        limit = limit or 120
        redis_client = getattr(request.app.state, "redis", None)
        if not redis_client:
            return

        identifier = get_client_identifier(request)
        key = f"rl:{self.namespace}:{identifier}"

        try:
            result = redis_client.eval(LUA_RATE_LIMIT, 1, key, limit, self.window_seconds)
            current, ttl = result[0], result[1]
            remaining = max(0, limit - current)
            reset_time = int(time.time()) + max(0, ttl)

            if response is not None:
                response.headers["X-RateLimit-Limit"] = str(limit)
                response.headers["X-RateLimit-Remaining"] = str(remaining)
                response.headers["X-RateLimit-Reset"] = str(reset_time)

            if current > limit:
                logger.warning(
                    "Rate limit excedido para %s no namespace %s (tentativa %s de %s)",
                    identifier,
                    self.namespace,
                    current,
                    limit,
                )
                safe(lambda: RATE_LIMITED.labels(namespace=self.namespace).inc())
                headers = {
                    "Retry-After": str(max(1, ttl)),
                    "X-RateLimit-Limit": str(limit),
                    "X-RateLimit-Remaining": "0",
                    "X-RateLimit-Reset": str(reset_time),
                }
                # Texto, não objeto: o frontend só exibe error.message quando é string.
                raise HTTPException(
                    status_code=429,
                    detail=f"Limite de requisições excedido. Tente novamente em {max(1, ttl)} segundos.",
                    headers=headers,
                )
        except RedisError as e:
            # Em caso de falha transitória do Redis, registra aviso e permite a requisição (fail-open resiliente)
            logger.warning("Falha de comunicação com Redis durante rate limiting: %s", e)
            return


BRASILIA = ZoneInfo("America/Sao_Paulo")

# Recusa sem contar se uma das chaves já está no limite; senão conta nas duas. Devolve o índice da
# chave estourada (1 = conta, 2 = global) ou 0.
LUA_COTA = """
for i, key in ipairs(KEYS) do
  if tonumber(redis.call('GET', key) or '0') >= tonumber(ARGV[i + 1]) then return i end
end
for _, key in ipairs(KEYS) do
  redis.call('INCR', key)
  redis.call('EXPIRE', key, ARGV[1])
end
return 0
"""


def debitar_cota_ia(request: Request, account: Account) -> None:
    """Debita uma pergunta ao assistente do dia, por conta e somando todas (teto de gasto com o LLM).

    Por conta, e não por sessão: um novo login não renova a cota. O dia vira à meia-noite de
    Brasília. Sem Redis configurado (testes), não conta. Com o Redis fora do ar, recusa: o teto
    de gasto não pode depender da disponibilidade dele.
    """
    settings = request.app.state.settings
    redis_client = getattr(request.app.state, "redis", None)
    if not settings.rate_limit_enabled or redis_client is None:
        return
    agora = datetime.now(BRASILIA)
    meia_noite = datetime.combine(agora.date() + timedelta(days=1), datetime.min.time(), BRASILIA)
    restante = int((meia_noite - agora).total_seconds()) + 1
    dia = agora.date().isoformat()
    chaves = [f"cota_ia:{dia}:conta:{account.id}", f"cota_ia:{dia}:global"]
    try:
        estourou = redis_client.eval(
            LUA_COTA,
            len(chaves),
            *chaves,
            restante + 3600,
            settings.rate_limit_ai_per_day,
            settings.rate_limit_ai_global_per_day,
        )
    except RedisError as e:
        logger.error("Redis indisponível; cota diária de IA recusando perguntas: %s", e)
        raise HTTPException(
            503,
            "O assistente está indisponível no momento. Tente novamente em instantes.",
            headers={"Retry-After": "30"},
        ) from e
    if estourou:
        quem = "Você atingiu" if estourou == 1 else "O assistente atingiu"
        escopo = "account" if estourou == 1 else "global"
        logger.warning("Cota diária de IA esgotada (%s)", "conta" if estourou == 1 else "global")
        safe(lambda: AI_QUOTA_REJECTIONS.labels(scope=escopo).inc())
        raise HTTPException(
            429,
            f"{quem} o limite diário de perguntas. Ele volta à meia-noite (horário de Brasília).",
            headers={"Retry-After": str(restante)},
        )


def cota_diaria_ia(request: Request, account: Account = Depends(require_account)):
    """Dependency das rotas de IA sem Idempotency-Key (/rag/query)."""
    debitar_cota_ia(request, account)
