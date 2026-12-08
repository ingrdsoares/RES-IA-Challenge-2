from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import select

from app.assistant.context import resolve_context
from app.assistant.models import Conversation, Message
from app.assistant.schemas import MessageInput
from app.companies.service import require_company, snapshot
from app.config import Settings
from app.evidence.service import (
    GUIDE_IMAGE_SIGNATURES,
    PDF_MEDIA_TYPE,
    guide_attachment_media_type,
    require_guide_attachment,
)
from app.jobs.models import Operation
from app.jobs.service import enqueue
from app.legal.ingest import storage_from_settings


def require_conversation(db, account_id, conversation_id, lock=False):
    query = select(Conversation).where(Conversation.id == conversation_id)
    if lock:
        query = query.with_for_update()
    conversation = db.scalar(query)
    if conversation is None:
        raise HTTPException(404, "Conversa não encontrada")
    company = require_company(db, account_id, conversation.company_id)
    return conversation, company


def submit_message(
    db,
    account_id: UUID,
    conversation_id: UUID,
    request: MessageInput,
    key: str,
    settings=None,
    cobrar_cota=None,
) -> Operation:
    settings = settings or Settings()
    conversation, company = require_conversation(db, account_id, conversation_id, lock=True)
    # Immutable request body is the idempotency fingerprint, including conversation scope.
    if request.confirmation_for and request.evidence_id:
        raise HTTPException(422, "A confirmação usa a guia da consulta original")
    excluded = {"evidence_id"} if request.evidence_id is None else set()
    payload = {
        "conversation_id": str(conversation.id),
        "request": request.model_dump(mode="json", exclude=excluded),
    }
    receipt = enqueue(
        db,
        "assistant.confirm" if request.confirmation_for else "assistant.answer",
        account_id,
        company.id,
        key,
        payload,
    )
    existing = db.scalar(
        select(Message).where(Message.operation_id == receipt.id, Message.role == "user")
    )
    if existing:
        if request.confirmation_for:
            return db.get(Operation, request.confirmation_for)
        return receipt
    if request.confirmation_for:
        operation = db.get(Operation, request.confirmation_for)
        if not operation or operation.owner_id != account_id or operation.company_id != company.id:
            raise HTTPException(404, "Operação não encontrada")
        original = db.scalar(
            select(Message).where(Message.operation_id == operation.id, Message.role == "user")
        )
        if not original or original.conversation_id != conversation.id:
            raise HTTPException(404, "Operação não encontrada")
        if operation.status != "awaiting_data" or request.confirmation is None:
            raise HTTPException(409, "Operação não aguarda esta confirmação")
        values = request.confirmation.model_dump(exclude_none=True, mode="json")
        missing = original.context.get("missing_fields", [])
        if set(values) != set(missing):
            raise HTTPException(422, "Confirme somente os campos solicitados")
        context = {**original.context, **values, "missing_fields": []}
        if "period" in values and context.get("evidence_id"):
            context["guide_period_confirmed"] = True
        if "regime" in values:
            context["company"] = {**context["company"], "regime": values["regime"]}
        calculation_fields = {
            "kind",
            "period",
            "revenue",
            "rbt12",
            "payroll12",
            "activity",
            "conditions_confirmed",
        }
        if (
            set(values) & (calculation_fields - {"period"})
            or original.context.get("calculation_input")
            or operation.payload.get("request", {}).get("calculation")
        ):
            candidate = (
                {**operation.payload.get("request", {}).get("calculation", {})}
                if operation.payload.get("request", {}).get("calculation")
                else {}
            )
            candidate.update(original.context.get("calculation_input", {}))
            if context.get("evidence_id") and candidate:
                context.setdefault("guide_retry_calculation", dict(candidate))
            candidate.update(
                {name: value for name, value in values.items() if name in calculation_fields}
            )
            if context.get("period"):
                candidate["period"] = context["period"]
            context["calculation_input"] = candidate
        original.context = context
        original.status = "queued"
        operation.status = "queued"
        operation.result = None
        operation.dispatched_at = None
        receipt.status = "succeeded"
        receipt.result = {"operation_id": str(operation.id)}
    else:
        if request.confirmation:
            raise HTTPException(422, "Confirmação exige operação de origem")
        operation = receipt
        evidence = None
        if request.evidence_id:
            evidence = require_guide_attachment(db, account_id, company.id, request.evidence_id)
            if evidence.kind == "guide" and not settings.guide_vision_available:
                raise HTTPException(503, "Leitura de guias indisponível")
            media_type = guide_attachment_media_type(
                storage_from_settings(settings), evidence.storage_key
            )
            if media_type is None:
                raise HTTPException(404, "Documento não encontrado")
            if evidence.kind == "declaration" and media_type != PDF_MEDIA_TYPE:
                raise HTTPException(422, "Selecione uma DASN-SIMEI em PDF")
            if evidence.kind == "guide" and media_type not in GUIDE_IMAGE_SIGNATURES:
                raise HTTPException(422, "Selecione uma guia em PNG ou JPEG")
        decision = resolve_context(snapshot(company), request)
        if evidence is not None and "period" in decision.missing_fields:
            # A guide brings its own month; a DASN-SIMEI covers a whole year.
            decision.missing_fields.remove("period")
            if evidence.kind == "guide":
                decision.context["guide_needs_period"] = True
        context = {**decision.context, "missing_fields": decision.missing_fields}
        if request.evidence_id:
            context["evidence_id"] = str(request.evidence_id)
        if request.calculation:
            context["calculation_input"] = request.calculation.model_dump(mode="json")
        operation.status = "awaiting_data" if decision.missing_fields else "queued"
        if decision.missing_fields:
            operation.result = {"missing_fields": decision.missing_fields}
    db.add(
        Message(
            id=uuid4(),
            conversation_id=conversation.id,
            operation_id=receipt.id,
            role="user",
            text=request.text,
            context=context,
            status=receipt.status,
        )
    )
    db.flush()
    from app.assistant.agents.executor import ensure_run

    if request.confirmation_for:
        run = ensure_run(db, operation, conversation, context)
        if run.confirmations >= settings.agent_max_confirmations:
            raise HTTPException(409, "Limite de confirmações atingido")
        run.revisions = [*run.revisions, {"revision": run.revision, "context": run.context}]
        run.revision += 1
        run.confirmations += 1
        run.context, run.status, run.deadline = context, "queued", None
    else:
        ensure_run(db, operation, conversation, context)
    # Só pergunta nova, já validada, gasta cota; o replay da mesma chave saiu acima. Se a cota
    # recusar, nada foi commitado: a operação some com o rollback.
    if cobrar_cota:
        cobrar_cota()
    return operation
