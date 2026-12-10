"""Healthcheck do worker: saúde = worker RQ deste contêiner com heartbeat recente no Redis."""

import socket
import sys
from datetime import UTC, datetime

from redis import Redis
from redis.exceptions import RedisError
from rq import Worker

from app.config import Settings


def worker_vivo(redis: Redis, hostname: str, max_idade: int = 60) -> bool:
    agora = datetime.now(UTC)
    for worker in Worker.all(connection=redis):
        if worker.hostname != hostname or worker.last_heartbeat is None:
            continue
        if (agora - worker.last_heartbeat).total_seconds() < max_idade:
            return True
    return False


def main() -> None:
    try:
        redis = Redis.from_url(Settings().redis_url, socket_timeout=3)
        vivo = worker_vivo(redis, socket.gethostname())
    except RedisError:
        vivo = False
    sys.exit(0 if vivo else 1)


if __name__ == "__main__":
    main()
