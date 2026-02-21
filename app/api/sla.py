"""SLA definition endpoints."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.models.contract import SLACreate
from app.services.contract_service import ContractService
from app.services.db_client import get_db_client

router = APIRouter()


@router.post("/contracts/{contract_id}/sla")
async def add_sla(contract_id: str, body: SLACreate, request: Request):
    db = get_db_client()
    svc = ContractService(db)
    sla = svc.add_sla(contract_id, body)
    return JSONResponse(status_code=201, content={"status": "ok", "data": sla})


@router.get("/contracts/{contract_id}/sla")
async def list_sla(contract_id: str, request: Request):
    db = get_db_client()
    svc = ContractService(db)
    slas = svc.list_sla(contract_id)
    return {"status": "ok", "data": slas}


@router.delete("/contracts/{contract_id}/sla/{sla_id}")
async def delete_sla(contract_id: str, sla_id: str, request: Request):
    db = get_db_client()
    svc = ContractService(db)
    svc.delete_sla(contract_id, sla_id)
    return {"status": "ok"}
