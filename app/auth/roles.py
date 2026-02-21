"""
Role resolution from Entra ID group memberships.

Roles:
  - ADMIN: full system access
  - AUDITOR: read-only on all data including audit/LLM logs
  - DOMAIN_OWNER:<domain>: create/approve within a domain
  - REQUESTER: create and edit own drafts (all authenticated users)
  - CONSUMER: read-only library access (all authenticated users)
"""

import logging

logger = logging.getLogger(__name__)

# Map of Entra group IDs → domain names for domain owners
# Loaded from config/DB at startup; simplified here for clarity
DOMAIN_OWNER_GROUPS: dict[str, str] = {}


def load_domain_owner_groups(db_client) -> None:
    """Load domain→group mapping from DB. Called at startup."""
    global DOMAIN_OWNER_GROUPS
    rows = db_client.execute(
        "SELECT group_id, domain FROM governance.data_contracts.domain_owners"
    )
    DOMAIN_OWNER_GROUPS = {row["group_id"]: row["domain"] for row in rows}
    logger.info("Loaded %d domain owner groups", len(DOMAIN_OWNER_GROUPS))


def resolve_roles(
    user_groups: list[str],
    admin_group_id: str,
    auditor_group_id: str,
) -> list[str]:
    """
    Resolve application roles from Entra group memberships.

    Returns a list of role strings the user holds.
    """
    roles = ["CONSUMER", "REQUESTER"]  # Every authenticated user

    if admin_group_id and admin_group_id in user_groups:
        roles.append("ADMIN")

    if auditor_group_id and auditor_group_id in user_groups:
        roles.append("AUDITOR")

    for group_id in user_groups:
        if group_id in DOMAIN_OWNER_GROUPS:
            domain = DOMAIN_OWNER_GROUPS[group_id]
            roles.append(f"DOMAIN_OWNER:{domain}")

    return roles


def require_role(user_roles: list[str], required: str) -> bool:
    """Check if user has the required role. ADMIN implies all roles."""
    if "ADMIN" in user_roles:
        return True
    if "SYSTEM" in user_roles:
        return True
    return required in user_roles


def require_any_role(user_roles: list[str], required: list[str]) -> bool:
    """Check if user has any of the required roles."""
    return any(require_role(user_roles, r) for r in required)


def can_approve_domain(user_roles: list[str], domain: str) -> bool:
    """Check if user can approve contracts in the given domain."""
    if "ADMIN" in user_roles:
        return True
    return f"DOMAIN_OWNER:{domain}" in user_roles
