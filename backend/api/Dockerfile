FROM python:3.12-slim
WORKDIR /srv

ARG APP_VERSION=0.1.0
ARG GIT_COMMIT_SHA=development
ARG BUILD_TIMESTAMP=unknown
ENV APP_VERSION=$APP_VERSION \
    GIT_COMMIT_SHA=$GIT_COMMIT_SHA \
    BUILD_TIMESTAMP=$BUILD_TIMESTAMP

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app app
COPY alembic.ini .
COPY migrations migrations
# O X-Forwarded-For só vale vindo da rede interna (nginx, Caddy, cloudflared): o IP do cliente
# chega certo ao rate limit e não pode ser forjado. --limit-concurrency responde 503 acima de
# 100 conexões simultâneas em vez de esgotar a memória.
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", \
     "--forwarded-allow-ips", "10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,127.0.0.1", \
     "--limit-concurrency", "100"]
