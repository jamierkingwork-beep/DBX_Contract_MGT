"""Schema expectations endpoints."""

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse

from app.models.contract import SchemaExpectationBulk
from app.services.contract_service import ContractService
from app.services.db_client import get_db_client

router = APIRouter()


@router.post("/contracts/{contract_id}/objects/{object_id}/schema")
async def set_schema_expectations(
    contract_id: str, object_id: str, body: SchemaExpectationBulk, request: Request
):
    """Bulk set/replace schema expectations for a contracted object."""
    db = get_db_client()
    svc = ContractService(db)
    result = svc.set_schema_expectations(contract_id, object_id, body.columns,
                                          confirmed_by=request.state.user_email)
    return {"status": "ok", "data": result}


@router.get("/contracts/{contract_id}/objects/{object_id}/schema")
async def get_schema_expectations(contract_id: str, object_id: str, request: Request):
    db = get_db_client()
    svc = ContractService(db)
    result = svc.get_schema_expectations(contract_id, object_id)
    return {"status": "ok", "data": result}


@router.post("/contracts/{contract_id}/objects/{object_id}/schema/scan")
async def scan_actual_schema(contract_id: str, object_id: str, request: Request):
    """Scan UC INFORMATION_SCHEMA for the actual schema of the asset."""
    db = get_db_client()
    svc = ContractService(db)
    obj = svc.get_contracted_object(contract_id, object_id)
    if not obj:
        return JSONResponse(status_code=404, content={"status": "error", "error": {"code": "NOT_FOUND"}})

    actual_schema = svc.scan_uc_schema(obj["asset_fqn"])
    return {"status": "ok", "data": actual_schema}
