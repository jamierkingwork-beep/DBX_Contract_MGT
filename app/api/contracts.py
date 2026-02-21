"""
Contract CRUD endpoints.

POST   /api/v1/contracts          — Create contract
GET    /api/v1/contracts          — List/search contracts
GET    /api/v1/contracts/{id}     — Get contract detail
PATCH  /api/v1/contracts/{id}     — Update contract metadata (DRAFT only)
POST   /api/v1/contracts/{id}/submit    — Submit for approval
POST   /api/v1/contracts/{id}/new-version — Create new version
"""

import logging
from uuid import uuid4

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from app.auth.roles import require_role
from app.models.contract import (
    ContractCreate,
    ContractUpdate,
    ContractStatus,
    VALID_TRANSITIONS,
)
from app.services.contract_service import ContractService
from app.services.audit_service import AuditService
from app.services.db_client import get_db_client

logger = logging.getLogger(__name__)
router = APIRouter()


def _user(request: Request) -> dict:
    return {
        "email": request.state.user_email,
        "groups": request.state.user_groups,
        "roles": request.state.user_roles,
    }


def _meta(request: Request) -> dict:
    from datetime import datetime, timezone

    return {
        "request_id": getattr(request.state, "correlation_id", str(uuid4())),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/contracts")
async def create_contract(body: ContractCreate, request: Request):
    """Create a new contract with initial version."""
    user = _user(request)
    db = get_db_client()
    svc = ContractService(db)
    audit = AuditService(db)

    contract_id = str(uuid4())
    version_id = str(uuid4())

    contract = svc.create_contract(
        contract_id=contract_id,
        version_id=version_id,
        body=body,
        created_by=user["email"],
    )

    audit.log(
        entity_type="CONTRACT",
        entity_id=contract_id,
        action="CREATED",
        new_value=contract,
        actor_upn=user["email"],
        correlation_id=getattr(request.state, "correlation_id", None),
        work_item_id=body.work_item_id,
    )

    return JSONResponse(
        status_code=201,
        content={"status": "ok", "data": contract, "meta": _meta(request)},
    )


@router.get("/contracts")
async def list_contracts(
    request: Request,
    domain: str | None = Query(None),
    data_product: str | None = Query(None),
    owner_group_id: str | None = Query(None),
    status: str | None = Query(None),
    asset_fqn: str | None = Query(None),
    requester: str | None = Query(None),
    q: str | None = Query(None),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    sort_by: str = Query("updated_at"),
    sort_order: str = Query("desc"),
):
    """List/search contracts with filters and pagination."""
    db = get_db_client()
    svc = ContractService(db)

    result = svc.list_contracts(
        domain=domain,
        data_product=data_product,
        owner_group_id=owner_group_id,
        status=status.split(",") if status else None,
        asset_fqn=asset_fqn,
        requester=requester,
        q=q,
        page=page,
        page_size=page_size,
        sort_by=sort_by,
        sort_order=sort_order,
    )

    return {"status": "ok", "data": result["items"], "meta": {
        **_meta(request),
        "total": result["total"],
        "page": page,
        "page_size": page_size,
    }}


@router.get("/contracts/{contract_id}")
async def get_contract(contract_id: str, request: Request):
    """Get full contract detail including current version."""
    db = get_db_client()
    svc = ContractService(db)

    contract = svc.get_contract_detail(contract_id)
    if not contract:
        return JSONResponse(
            status_code=404,
            content={"status": "error", "error": {
                "code": "NOT_FOUND", "message": f"Contract {contract_id} not found"
            }, "meta": _meta(request)},
        )

    return {"status": "ok", "data": contract, "meta": _meta(request)}


@router.patch("/contracts/{contract_id}")
async def update_contract(contract_id: str, body: ContractUpdate, request: Request):
    """Update contract metadata. Only allowed in DRAFT_PENDING_REQUESTER status."""
    user = _user(request)
    db = get_db_client()
    svc = ContractService(db)
    audit = AuditService(db)

    contract = svc.get_contract_detail(contract_id)
    if not contract:
        return JSONResponse(status_code=404, content={
            "status": "error",
            "error": {"code": "NOT_FOUND", "message": "Contract not found"},
        })

    if contract["status"] != ContractStatus.DRAFT_PENDING_REQUESTER:
        return JSONResponse(status_code=409, content={
            "status": "error",
            "error": {"code": "CONFLICT", "message": "Can only edit contracts in DRAFT status"},
        })

    old_value = {k: contract.get(k) for k in body.model_dump(exclude_unset=True)}
    updated = svc.update_contract(contract_id, body, updated_by=user["email"])

    audit.log(
        entity_type="CONTRACT",
        entity_id=contract_id,
        action="UPDATED",
        old_value=old_value,
        new_value=body.model_dump(exclude_unset=True),
        actor_upn=user["email"],
        correlation_id=getattr(request.state, "correlation_id", None),
    )

    return {"status": "ok", "data": updated, "meta": _meta(request)}


@router.post("/contracts/{contract_id}/submit")
async def submit_for_approval(contract_id: str, request: Request):
    """Submit a draft contract for approval."""
    user = _user(request)
    db = get_db_client()
    svc = ContractService(db)
    audit = AuditService(db)

    contract = svc.get_contract_detail(contract_id)
    if not contract:
        return JSONResponse(status_code=404, content={
            "status": "error",
            "error": {"code": "NOT_FOUND", "message": "Contract not found"},
        })

    if contract["status"] != ContractStatus.DRAFT_PENDING_REQUESTER:
        return JSONResponse(status_code=409, content={
            "status": "error",
            "error": {"code": "CONFLICT", "message": "Only DRAFT contracts can be submitted"},
        })

    # Validate contract completeness
    errors = svc.validate_for_submission(contract_id)
    if errors:
        return JSONResponse(status_code=400, content={
            "status": "error",
            "error": {"code": "VALIDATION_ERROR", "message": "Contract not ready", "details": errors},
        })

    updated = svc.transition_status(
        contract_id, ContractStatus.PENDING_APPROVAL, user["email"]
    )

    audit.log(
        entity_type="CONTRACT",
        entity_id=contract_id,
        action="SUBMITTED_FOR_APPROVAL",
        old_value={"status": ContractStatus.DRAFT_PENDING_REQUESTER},
        new_value={"status": ContractStatus.PENDING_APPROVAL},
        actor_upn=user["email"],
        correlation_id=getattr(request.state, "correlation_id", None),
    )

    return {"status": "ok", "data": updated, "meta": _meta(request)}


@router.post("/contracts/{contract_id}/new-version")
async def create_new_version(contract_id: str, request: Request):
    """Create a new version of an existing contract (copies current spec)."""
    user = _user(request)
    db = get_db_client()
    svc = ContractService(db)
    audit = AuditService(db)

    contract = svc.get_contract_detail(contract_id)
    if not contract:
        return JSONResponse(status_code=404, content={
            "status": "error",
            "error": {"code": "NOT_FOUND", "message": "Contract not found"},
        })

    if contract["status"] not in (
        ContractStatus.APPROVED, ContractStatus.ACTIVE, ContractStatus.REJECTED
    ):
        return JSONResponse(status_code=409, content={
            "status": "error",
            "error": {"code": "CONFLICT", "message": "Cannot create new version in current status"},
        })

    new_version = svc.create_new_version(contract_id, created_by=user["email"])

    audit.log(
        entity_type="CONTRACT",
        entity_id=contract_id,
        action="NEW_VERSION_CREATED",
        new_value={"version_id": new_version["version_id"], "version_number": new_version["version_number"]},
        actor_upn=user["email"],
        correlation_id=getattr(request.state, "correlation_id", None),
    )

    return {"status": "ok", "data": new_version, "meta": _meta(request)}
