"""Draft session and prefill endpoints."""

import logging
from uuid import uuid4

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.models.contract import DraftCreate
from app.services.contract_service import ContractService
from app.services.prefill_service import PrefillService
from app.services.audit_service import AuditService
from app.services.notification_service import NotificationService
from app.services.db_client import get_db_client

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/drafts")
async def create_draft(body: DraftCreate, request: Request):
    """
    Create a draft session — primary entry point for ADO webhook.

    Side effects:
    - Creates contract (DRAFT_PENDING_REQUESTER)
    - Creates draft_session
    - Creates work_item_link
    - Triggers async LLM prefill
    - Sends invitation notification to requester
    """
    db = get_db_client()
    svc = ContractService(db)
    audit = AuditService(db)
    notifier = NotificationService(db)

    contract_id = str(uuid4())
    draft_id = str(uuid4())
    version_id = str(uuid4())

    # Create contract shell
    contract = svc.create_contract_from_draft(
        contract_id=contract_id,
        version_id=version_id,
        draft_id=draft_id,
        body=body,
    )

    audit.log("CONTRACT", contract_id, "CREATED",
              new_value={"initiated_by": "ADO_HOOK", "work_item_id": body.work_item_id},
              actor_upn="SYSTEM:ADO_HOOK",
              work_item_id=body.work_item_id)

    # Trigger async LLM prefill
    prefill_svc = PrefillService(db)
    prefill_svc.trigger_prefill_async(draft_id, contract_id, body)

    # Notify requester
    notifier.send_draft_invitation(
        requester_upn=body.requester_upn,
        contract_id=contract_id,
        work_item_id=body.work_item_id,
    )

    return JSONResponse(
        status_code=201,
        content={
            "status": "ok",
            "data": {
                "draft_id": draft_id,
                "contract_id": contract_id,
                "prefill_status": "IN_PROGRESS",
            },
        },
    )


@router.get("/drafts/{draft_id}/prefill-status")
async def get_prefill_status(draft_id: str, request: Request):
    """Poll prefill progress for a draft session."""
    db = get_db_client()
    svc = ContractService(db)
    draft = svc.get_draft_session(draft_id)
    if not draft:
        return JSONResponse(status_code=404, content={
            "status": "error", "error": {"code": "NOT_FOUND"},
        })

    result = {
        "draft_id": draft_id,
        "prefill_status": draft["prefill_status"],
        "prefill_response_id": draft.get("prefill_response_id"),
    }

    if draft["prefill_status"] == "COMPLETED":
        suggestions = svc.get_prefill_suggestions(draft_id)
        result["suggestions"] = suggestions

    return {"status": "ok", "data": result}
