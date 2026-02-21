"""DQ rules CRUD endpoints."""

from uuid import uuid4
from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.models.contract import DQRuleCreate, DQRuleUpdate
from app.services.contract_service import ContractService
from app.services.audit_service import AuditService
from app.services.db_client import get_db_client

router = APIRouter()


@router.post("/contracts/{contract_id}/rules")
async def add_dq_rule(contract_id: str, body: DQRuleCreate, request: Request):
    db = get_db_client()
    svc = ContractService(db)
    audit = AuditService(db)
    rule = svc.add_dq_rule(contract_id, body)
    audit.log("RULE", rule["rule_id"], "CREATED", new_value=body.model_dump(),
              actor_upn=request.state.user_email)
    return JSONResponse(status_code=201, content={"status": "ok", "data": rule})


@router.get("/contracts/{contract_id}/rules")
async def list_dq_rules(contract_id: str, request: Request):
    db = get_db_client()
    svc = ContractService(db)
    rules = svc.list_dq_rules(contract_id)
    return {"status": "ok", "data": rules}


@router.patch("/contracts/{contract_id}/rules/{rule_id}")
async def update_dq_rule(contract_id: str, rule_id: str, body: DQRuleUpdate, request: Request):
    db = get_db_client()
    svc = ContractService(db)
    audit = AuditService(db)
    updated = svc.update_dq_rule(contract_id, rule_id, body)
    audit.log("RULE", rule_id, "UPDATED", new_value=body.model_dump(exclude_unset=True),
              actor_upn=request.state.user_email)
    return {"status": "ok", "data": updated}


@router.delete("/contracts/{contract_id}/rules/{rule_id}")
async def delete_dq_rule(contract_id: str, rule_id: str, request: Request):
    db = get_db_client()
    svc = ContractService(db)
    audit = AuditService(db)
    svc.delete_dq_rule(contract_id, rule_id)
    audit.log("RULE", rule_id, "DELETED", actor_upn=request.state.user_email)
    return {"status": "ok"}


@router.patch("/contracts/{contract_id}/rules/{rule_id}/toggle")
async def toggle_dq_rule(contract_id: str, rule_id: str, request: Request):
    """Enable/disable a rule. Allowed in any status (operational toggle)."""
    db = get_db_client()
    svc = ContractService(db)
    audit = AuditService(db)
    result = svc.toggle_dq_rule(contract_id, rule_id)
    audit.log("RULE", rule_id, "RULE_TOGGLED", new_value={"enabled": result["enabled"]},
              actor_upn=request.state.user_email)
    return {"status": "ok", "data": result}
