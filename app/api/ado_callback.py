"""ADO service hook webhook receiver."""

import logging
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.models.contract import DraftCreate

logger = logging.getLogger(__name__)
router = APIRouter()


@router.post("/ado/callback")
async def ado_webhook(request: Request):
    """
    Receive ADO service hook webhook.

    Auth: X-ADO-Secret header validated in AuthMiddleware.
    Parses ADO webhook payload and delegates to draft creation.
    """
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse(status_code=400, content={
            "status": "error", "error": {"code": "VALIDATION_ERROR", "message": "Invalid JSON"},
        })

    resource = payload.get("resource", {})
    fields = resource.get("fields", {})

    # Check if "Data Contract Required" toggle is set
    contract_required = fields.get("Custom.DataContractRequired", False)
    if not contract_required:
        return {"status": "ok", "message": "Data Contract not required — skipping"}

    work_item_id = str(resource.get("id", ""))
    work_item_url = resource.get("_links", {}).get("html", {}).get("href", "")
    work_item_type = fields.get("System.WorkItemType", "")
    ado_project = resource.get("fields", {}).get("System.TeamProject", "")
    area_path = fields.get("System.AreaPath", "")
    assigned_to = fields.get("System.AssignedTo", {})
    requester_upn = assigned_to.get("uniqueName", "") if isinstance(assigned_to, dict) else ""

    if not work_item_id or not requester_upn:
        return JSONResponse(status_code=400, content={
            "status": "error",
            "error": {"code": "VALIDATION_ERROR", "message": "Missing work_item_id or requester"},
        })

    # Delegate to the drafts endpoint logic (import to avoid circular)
    from app.api.drafts import create_draft as _create

    draft_body = DraftCreate(
        work_item_id=work_item_id,
        work_item_url=work_item_url,
        work_item_type=work_item_type,
        ado_project=ado_project,
        ado_area_path=area_path,
        requester_upn=requester_upn,
    )

    return await _create(draft_body, request)
