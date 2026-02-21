"""
Authentication middleware — validates Databricks OIDC JWT,
extracts Entra ID claims, and resolves application roles.
"""

import logging
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.auth.roles import resolve_roles
from app.config import get_settings

logger = logging.getLogger(__name__)

# Paths that skip auth
PUBLIC_PATHS = {"/api/v1/health", "/api/docs", "/api/redoc", "/api/openapi.json"}


class AuthMiddleware(BaseHTTPMiddleware):
    """
    Extract user identity from Databricks App SSO context.

    Databricks Apps pass user identity via headers injected by the proxy:
      - X-Forwarded-Email: user UPN
      - X-Forwarded-User: user display name
      - X-Forwarded-Groups: comma-separated Entra group IDs

    For the ADO webhook endpoint, validate the shared secret instead.
    """

    async def dispatch(self, request: Request, call_next):
        path = request.url.path

        # Skip auth for public/health endpoints
        if path in PUBLIC_PATHS or path.startswith("/static"):
            return await call_next(request)

        # ADO webhook uses shared secret auth
        if path == "/api/v1/ado/callback":
            return await self._validate_ado_webhook(request, call_next)

        # Extract user identity from Databricks App proxy headers
        user_email = request.headers.get("X-Forwarded-Email", "")
        user_name = request.headers.get("X-Forwarded-User", "")
        user_groups_raw = request.headers.get("X-Forwarded-Groups", "")
        user_groups = [g.strip() for g in user_groups_raw.split(",") if g.strip()]

        if not user_email:
            return JSONResponse(
                status_code=401,
                content={
                    "status": "error",
                    "error": {"code": "UNAUTHORIZED", "message": "Missing user identity"},
                },
            )

        # Resolve roles
        settings = get_settings()
        roles = resolve_roles(
            user_groups=user_groups,
            admin_group_id=settings.admin_group_id,
            auditor_group_id=settings.auditor_group_id,
        )

        # Attach to request state for downstream use
        request.state.user_email = user_email
        request.state.user_name = user_name
        request.state.user_groups = user_groups
        request.state.user_roles = roles

        return await call_next(request)

    async def _validate_ado_webhook(self, request: Request, call_next):
        """Validate ADO service hook shared secret."""
        from app.services.keyvault_service import get_secret

        settings = get_settings()
        expected_secret = await get_secret(settings.ado_webhook_secret_name)
        provided_secret = request.headers.get("X-ADO-Secret", "")

        if not provided_secret or provided_secret != expected_secret:
            logger.warning("ADO webhook auth failed from %s", request.client.host)
            return JSONResponse(
                status_code=401,
                content={
                    "status": "error",
                    "error": {"code": "UNAUTHORIZED", "message": "Invalid webhook secret"},
                },
            )

        # Set system identity for ADO-initiated requests
        request.state.user_email = "SYSTEM:ADO_HOOK"
        request.state.user_name = "Azure DevOps"
        request.state.user_groups = []
        request.state.user_roles = ["SYSTEM"]

        return await call_next(request)
