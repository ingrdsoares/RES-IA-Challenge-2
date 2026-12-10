from datetime import UTC, datetime
from uuid import UUID

from redis import Redis
from rq import Queue, Worker
from sqlalchemy import select

from app.config import Settings
from app.db import session_factory
from app.jobs.errors import AssistantStageFailed, JobDeferred
from app.jobs.models import Operation
from app.observabilidade.logs import configurar_logs

# Only trusted application code registers handlers, never request payloads.
HANDLERS = {}


def execute(factory, operation_id: UUID, handlers: dict):
    with factory.begin() as db:
        operation = db.scalar(
            select(Operation).where(Operation.id == operation_id).with_for_update()
        )
        if operation is None or operation.status != "queued":
            return
        operation.attempts += 1
        operation.status = "running"
        # Só a primeira ida a running conta: retentativas não reiniciam o relógio.
        operation.started_at = operation.started_at or datetime.now(UTC)
        try:
            with db.begin_nested():
                handler = handlers[operation.kind]
                operation.result = handler(db, operation)
                db.flush()
            operation.status = "succeeded"
            operation.error = None
            operation.finished_at = datetime.now(UTC)
        except JobDeferred:
            operation.attempts -= 1
            operation.status = "queued"
            operation.dispatched_at = None
        except Exception as exc:
            if isinstance(exc, AssistantStageFailed):
                operation.result = {"stages": exc.stages, "checkpoint": exc.checkpoint}
            # No exception contents: they may contain private data.
            operation.error = "operation_failed"
            operation.status = "failed" if operation.attempts >= 3 else "queued"
            operation.dispatched_at = None
            if operation.status == "failed":
                operation.finished_at = datetime.now(UTC)
            if operation.kind == "assistant.answer" and operation.status == "failed":
                from app.assistant.models import Message

                message = db.scalar(
                    select(Message).where(
                        Message.operation_id == operation.id, Message.role == "user"
                    )
                )
                if message:
                    message.status = "failed"
            if operation.kind == "legal.ingest" and operation.status == "failed":
                from app.legal.models import NormVersion

                version = db.get(NormVersion, UUID(operation.payload["version_id"]))
                if version and version.status != "ready":
                    version.status = "failed"


def run_operation(operation_id: str) -> None:
    from app.assistant.orchestrator import answer_message
    from app.companies import models as company_models  # noqa: F401
    from app.legal import models as legal_models  # noqa: F401
    from app.legal.ingest import handle_ingestion
    from app.reminders import service as reminders

    HANDLERS["assistant.answer"] = answer_message
    HANDLERS["legal.ingest"] = handle_ingestion
    HANDLERS[reminders.KIND] = reminders.send
    settings = Settings()
    factory = session_factory(settings.database_url)
    try:
        with factory() as db:
            operation = db.get(Operation, UUID(operation_id))
            is_assistant = operation is not None and operation.kind == "assistant.answer"
        if is_assistant:
            from app.assistant.agents.executor import execute_run
            from app.prompt_management import flush

            try:
                execute_run(factory, UUID(operation_id), settings=settings)
            finally:
                # RQ exits the forked job process without running SDK exit hooks.
                flush()
        else:
            execute(factory, UUID(operation_id), HANDLERS)
    finally:
        factory.kw["bind"].dispose()


def main():
    configurar_logs("worker")
    redis = Redis.from_url(Settings().redis_url, socket_timeout=3)
    Worker([Queue("sd", connection=redis)], connection=redis).work()


if __name__ == "__main__":
    main()
