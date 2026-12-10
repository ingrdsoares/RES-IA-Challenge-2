from datetime import UTC, datetime, timedelta


def test_worker_vivo_com_heartbeat_recente(client):
    from app.jobs.healthcheck import worker_vivo
    from rq import Worker

    redis = client.app.state.redis
    worker = Worker(["sd"], connection=redis)
    worker.register_birth()
    worker.heartbeat()
    assert worker_vivo(redis, worker.hostname) is True


def test_worker_sem_heartbeat_nao_esta_vivo(client):
    from app.jobs.healthcheck import worker_vivo
    from rq import Worker
    from rq.utils import utcformat

    redis = client.app.state.redis
    worker = Worker(["sd"], connection=redis)
    worker.register_birth()
    assert worker_vivo(redis, "outro-host") is False

    redis.hset(worker.key, "last_heartbeat", utcformat(datetime.now(UTC) - timedelta(minutes=5)))
    assert worker_vivo(redis, worker.hostname) is False
