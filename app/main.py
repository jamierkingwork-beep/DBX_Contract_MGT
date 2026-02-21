"""
Data Contract Management — Databricks App Entry Point

FastAPI application for managing data contracts across the enterprise lakehouse.
Hosted on Databricks Apps with SSO passthrough from Entra ID.
"""

import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates

from app.api.health import router as health_router
from app.api.contracts import router as contracts_router
from app.api.objects import router as objects_router
from app.api.schema import router as schema_router
from app.api.rules import router as rules_router
from app.api.sla import router as sla_router
from app.api.responsibilities import router as responsibilities_router
from app.api.approvals import router as approvals_router
from app.api.drafts import router as drafts_router
from app.api.ado_callback import router as ado_router
from app.api.dq import router as dq_router
from app.api.incidents import router as incidents_router
from app.api.uc_lookup import router as uc_router
from app.api.activation import router as activation_router
from app.api.admin import router as admin_router
from app.api.ui_routes import router as ui_router
from app.auth.middleware import AuthMiddleware
from app.middleware.error_handler import error_handler_middleware
from app.middleware.correlation import CorrelationIdMiddleware
from app.config import get_settings

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events."""
    settings = get_settings()
    logger.info(
        "Data Contract Management App starting — catalog=%s, schema=%s",
        settings.uc_catalog,
        settings.uc_schema,
    )
    yield
    logger.info("Data Contract Management App shutting down")


def create_app() -> FastAPI:
    """Application factory."""
    settings = get_settings()

    app = FastAPI(
        title="Data Contract Management",
        description="Enterprise data contract lifecycle management for Databricks",
        version="0.1.0",
        docs_url="/api/docs" if settings.debug else None,
        redoc_url="/api/redoc" if settings.debug else None,
        lifespan=lifespan,
    )

    # Middleware (order matters — outermost first)
    app.add_middleware(CorrelationIdMiddleware)
    app.add_middleware(AuthMiddleware)
    app.middleware("http")(error_handler_middleware)

    # Static files
    app.mount("/static", StaticFiles(directory="app/ui/static"), name="static")

    # API routers
    app.include_router(health_router, prefix="/api/v1", tags=["health"])
    app.include_router(contracts_router, prefix="/api/v1", tags=["contracts"])
    app.include_router(objects_router, prefix="/api/v1", tags=["objects"])
    app.include_router(schema_router, prefix="/api/v1", tags=["schema"])
    app.include_router(rules_router, prefix="/api/v1", tags=["rules"])
    app.include_router(sla_router, prefix="/api/v1", tags=["sla"])
    app.include_router(responsibilities_router, prefix="/api/v1", tags=["responsibilities"])
    app.include_router(approvals_router, prefix="/api/v1", tags=["approvals"])
    app.include_router(drafts_router, prefix="/api/v1", tags=["drafts"])
    app.include_router(ado_router, prefix="/api/v1", tags=["ado"])
    app.include_router(dq_router, prefix="/api/v1", tags=["dq"])
    app.include_router(incidents_router, prefix="/api/v1", tags=["incidents"])
    app.include_router(uc_router, prefix="/api/v1", tags=["uc"])
    app.include_router(activation_router, prefix="/api/v1", tags=["activation"])
    app.include_router(admin_router, prefix="/api/v1/admin", tags=["admin"])

    # UI routes (server-rendered)
    app.include_router(ui_router, tags=["ui"])

    return app


app = create_app()
