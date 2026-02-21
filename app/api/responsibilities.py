"""Responsibility assignment endpoints."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.models.contract import ResponsibilityCreate
from app.services.contract_service import ContractService
from app.services.db_client import get_db_client

router = APIRouter()


@router.post("/contracts/{contract_id}/responsibilities")
async def add_responsibility(contract_id: str, body: ResponsibilityCreate, request: Request):
    db = get_db_client()
    svc = ContractService(db)
    resp = svc.add_responsibility(contract_id, body, assigned_by=request.state.user_email)
    return JSONResponse(status_code=201, content={"status": "ok", "data": resp})


@router.get("/contracts/{contract_id}/responsibilities")
async def list_responsibilities(contract_id: str, request: Request):
    db = get_db_client()
    svc = ContractService(db)
    items = svc.list_responsibilities(contract_id)
    return {"status": "ok", "data": items}


@router.delete("/contracts/{contract_id}/responsibilities/{responsibility_id}")
async def remove_responsibility(contract_id: str, responsibility_id: str, request: Request):
    db = get_db_client()
    svc = ContractService(db)
    svc.remove_responsibility(contract_id, responsibility_id)
    return {"status": "ok"}
