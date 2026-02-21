"""Contracted objects endpoints."""

from uuid import uuid4
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.models.contract import ContractedObjectCreate
from app.services.contract_service import ContractService
from app.services.audit_service import AuditService
from app.services.db_client import get_db_client

router = APIRouter()


@router.post("/contracts/{contract_id}/objects")
async def add_contracted_object(contract_id: str, body: ContractedObjectCreate, request: Request):
    db = get_db_client()
    svc = ContractService(db)
    audit = AuditService(db)

    contract = svc.get_contract_detail(contract_id)
    if not contract:
        return JSONResponse(status_code=404, content={"status": "error", "error": {"code": "NOT_FOUND"}})

    obj = svc.add_contracted_object(contract_id, contract["current_version_id"], body)

    audit.log("CONTRACT", contract_id, "OBJECT_ADDED",
              new_value={"object_id": obj["object_id"], "asset_fqn": body.asset_fqn},
              actor_upn=request.state.user_email)

    return JSONResponse(status_code=201, content={"status": "ok", "data": obj})


@router.get("/contracts/{contract_id}/objects")
async def list_contracted_objects(contract_id: str, request: Request):
    db = get_db_client()
    svc = ContractService(db)
    objects = svc.list_contracted_objects(contract_id)
    return {"status": "ok", "data": objects}


@router.delete("/contracts/{contract_id}/objects/{object_id}")
async def remove_contracted_object(contract_id: str, object_id: str, request: Request):
    db = get_db_client()
    svc = ContractService(db)
    audit = AuditService(db)

    svc.remove_contracted_object(contract_id, object_id)
    audit.log("CONTRACT", contract_id, "OBJECT_REMOVED",
              old_value={"object_id": object_id}, actor_upn=request.state.user_email)

    return {"status": "ok"}
