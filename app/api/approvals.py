"""Approval workflow endpoints."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.auth.roles import can_approve_domain
from app.models.contract import ApprovalAction, RejectionAction, ContractStatus
from app.services.contract_service import ContractService
from app.services.audit_service import AuditService
from app.services.db_client import get_db_client

router = APIRouter()


@router.post("/contracts/{contract_id}/approve")
async def approve_contract(contract_id: str, body: ApprovalAction, request: Request):
    """Approve a contract. Requires ADMIN or DOMAIN_OWNER role for the contract's domain."""
    db = get_db_client()
    svc = ContractService(db)
    audit = AuditService(db)

    contract = svc.get_contract_detail(contract_id)
    if not contract:
        return JSONResponse(status_code=404, content={
            "status": "error", "error": {"code": "NOT_FOUND"},
        })

    if contract["status"] != ContractStatus.PENDING_APPROVAL:
        return JSONResponse(status_code=409, content={
            "status": "error", "error": {"code": "CONFLICT", "message": "Contract not pending approval"},
        })

    if not can_approve_domain(request.state.user_roles, contract["domain"]):
        return JSONResponse(status_code=403, content={
            "status": "error", "error": {"code": "FORBIDDEN", "message": "Not authorized to approve this domain"},
        })

    updated = svc.approve_contract(contract_id, approved_by=request.state.user_email, comment=body.comment)

    audit.log("CONTRACT", contract_id, "APPROVED",
              old_value={"status": "PENDING_APPROVAL"},
              new_value={"status": "APPROVED", "approved_by": request.state.user_email},
              actor_upn=request.state.user_email,
              correlation_id=getattr(request.state, "correlation_id", None))

    return {"status": "ok", "data": updated}


@router.post("/contracts/{contract_id}/reject")
async def reject_contract(contract_id: str, body: RejectionAction, request: Request):
    """Reject a contract with a reason."""
    db = get_db_client()
    svc = ContractService(db)
    audit = AuditService(db)

    contract = svc.get_contract_detail(contract_id)
    if not contract:
        return JSONResponse(status_code=404, content={
            "status": "error", "error": {"code": "NOT_FOUND"},
        })

    if contract["status"] != ContractStatus.PENDING_APPROVAL:
        return JSONResponse(status_code=409, content={
            "status": "error", "error": {"code": "CONFLICT"},
        })

    if not can_approve_domain(request.state.user_roles, contract["domain"]):
        return JSONResponse(status_code=403, content={
            "status": "error", "error": {"code": "FORBIDDEN"},
        })

    updated = svc.reject_contract(contract_id, rejected_by=request.state.user_email, reason=body.reason)

    audit.log("CONTRACT", contract_id, "REJECTED",
              new_value={"status": "REJECTED", "reason": body.reason},
              actor_upn=request.state.user_email)

    return {"status": "ok", "data": updated}
