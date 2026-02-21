"""DQ execution and results endpoints."""

from fastapi import APIRouter, Query, Request
from fastapi.responses import JSONResponse

from app.services.dq_service import DQService
from app.services.db_client import get_db_client

router = APIRouter()


@router.post("/contracts/{contract_id}/dq/run")
async def trigger_dq_run(contract_id: str, request: Request):
    """Trigger an ad-hoc DQ run for a contract."""
    db = get_db_client()
    svc = DQService(db)
    run = svc.trigger_run(contract_id, triggered_by="MANUAL", actor=request.state.user_email)
    return JSONResponse(status_code=202, content={"status": "ok", "data": {"run_id": run["run_id"]}})


@router.get("/contracts/{contract_id}/dq/runs")
async def list_dq_runs(contract_id: str, request: Request,
                       page: int = Query(1, ge=1), page_size: int = Query(20, ge=1, le=100)):
    db = get_db_client()
    svc = DQService(db)
    runs = svc.list_runs(contract_id, page=page, page_size=page_size)
    return {"status": "ok", "data": runs}


@router.get("/dq/runs/{run_id}")
async def get_dq_run(run_id: str, request: Request):
    db = get_db_client()
    svc = DQService(db)
    run = svc.get_run_detail(run_id)
    if not run:
        return JSONResponse(status_code=404, content={"status": "error", "error": {"code": "NOT_FOUND"}})
    return {"status": "ok", "data": run}


@router.get("/contracts/{contract_id}/dq/summary")
async def get_dq_summary(contract_id: str, request: Request):
    """Aggregated DQ health: pass rate, trend, open incidents."""
    db = get_db_client()
    svc = DQService(db)
    summary = svc.get_contract_dq_summary(contract_id)
    return {"status": "ok", "data": summary}
