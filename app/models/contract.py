"""
Pydantic models for contract entities — request/response schemas.
"""

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class ContractStatus(str, Enum):
    DRAFT_PENDING_REQUESTER = "DRAFT_PENDING_REQUESTER"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    ACTIVE = "ACTIVE"
    DEPRECATED = "DEPRECATED"
    REJECTED = "REJECTED"


class AssetType(str, Enum):
    TABLE = "TABLE"
    VIEW = "VIEW"
    FILE_PATH = "FILE_PATH"
    API_ENDPOINT = "API_ENDPOINT"


class MedallionLayer(str, Enum):
    BRONZE = "BRONZE"
    SILVER = "SILVER"
    GOLD = "GOLD"


class RuleType(str, Enum):
    NOT_NULL = "NOT_NULL"
    UNIQUE = "UNIQUE"
    RANGE = "RANGE"
    REGEX = "REGEX"
    CUSTOM_SQL = "CUSTOM_SQL"
    REFERENTIAL = "REFERENTIAL"
    FRESHNESS = "FRESHNESS"


class Severity(str, Enum):
    CRITICAL = "CRITICAL"
    WARNING = "WARNING"
    INFO = "INFO"


class SLAType(str, Enum):
    FRESHNESS = "FRESHNESS"
    AVAILABILITY = "AVAILABILITY"
    RESPONSE_TIME = "RESPONSE_TIME"


class Classification(str, Enum):
    PUBLIC = "PUBLIC"
    INTERNAL = "INTERNAL"
    SENSITIVE = "SENSITIVE"
    PII = "PII"
    RESTRICTED = "RESTRICTED"


class IncidentStatus(str, Enum):
    OPEN = "OPEN"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    RESOLVED = "RESOLVED"
    FALSE_POSITIVE = "FALSE_POSITIVE"


# ──── Valid Status Transitions ────
VALID_TRANSITIONS: dict[ContractStatus, list[ContractStatus]] = {
    ContractStatus.DRAFT_PENDING_REQUESTER: [
        ContractStatus.PENDING_APPROVAL,
    ],
    ContractStatus.PENDING_APPROVAL: [
        ContractStatus.APPROVED,
        ContractStatus.REJECTED,
        ContractStatus.DRAFT_PENDING_REQUESTER,  # Request changes
    ],
    ContractStatus.APPROVED: [
        ContractStatus.ACTIVE,
        ContractStatus.DRAFT_PENDING_REQUESTER,  # New version
    ],
    ContractStatus.ACTIVE: [
        ContractStatus.DEPRECATED,
        ContractStatus.DRAFT_PENDING_REQUESTER,  # New version
    ],
    ContractStatus.DEPRECATED: [],
    ContractStatus.REJECTED: [
        ContractStatus.DRAFT_PENDING_REQUESTER,  # Rework
    ],
}


# ──── Request Models ────

class ContractCreate(BaseModel):
    contract_name: str = Field(..., min_length=5, max_length=200)
    domain: str = Field(..., min_length=1)
    data_product: Optional[str] = None
    purpose: Optional[str] = None
    owner_group_id: str = Field(...)
    owner_group_name: Optional[str] = None
    work_item_id: Optional[str] = None
    work_item_url: Optional[str] = None


class ContractUpdate(BaseModel):
    contract_name: Optional[str] = Field(None, min_length=5, max_length=200)
    domain: Optional[str] = None
    data_product: Optional[str] = None
    purpose: Optional[str] = None
    owner_group_id: Optional[str] = None
    owner_group_name: Optional[str] = None


class ContractedObjectCreate(BaseModel):
    asset_fqn: str = Field(..., pattern=r"^[a-zA-Z0-9_]+\.[a-zA-Z0-9_]+\.[a-zA-Z0-9_]+$")
    asset_type: AssetType = AssetType.TABLE
    medallion_layer: Optional[MedallionLayer] = None
    description: Optional[str] = None


class SchemaExpectationItem(BaseModel):
    column_name: str
    data_type: str
    is_nullable: bool = True
    is_primary_key: bool = False
    description: Optional[str] = None
    classification: Optional[Classification] = None
    ai_suggested: bool = False


class SchemaExpectationBulk(BaseModel):
    columns: list[SchemaExpectationItem]


class DQRuleCreate(BaseModel):
    rule_name: str = Field(..., min_length=1, max_length=200)
    rule_type: RuleType
    object_id: str
    rule_expression: str = Field(..., min_length=10)
    severity: Severity = Severity.WARNING
    threshold_pct: float = Field(0.0, ge=0.0, le=100.0)
    is_blocking: bool = False
    ai_suggested: bool = False


class DQRuleUpdate(BaseModel):
    rule_name: Optional[str] = None
    rule_expression: Optional[str] = None
    severity: Optional[Severity] = None
    threshold_pct: Optional[float] = None
    is_blocking: Optional[bool] = None
    enabled: Optional[bool] = None


class SLACreate(BaseModel):
    object_id: Optional[str] = None
    sla_type: SLAType
    metric: str
    target_value: str
    measurement_window: str = "DAILY"
    escalation_minutes: int = Field(60, ge=5)


class ResponsibilityCreate(BaseModel):
    role: str = Field(..., pattern=r"^(OWNER|STEWARD|CONSUMER|APPROVER|SUPPORT)$")
    principal_type: str = Field(..., pattern=r"^(GROUP|USER)$")
    principal_id: str
    principal_name: Optional[str] = None


class ApprovalAction(BaseModel):
    comment: Optional[str] = None


class RejectionAction(BaseModel):
    reason: str = Field(..., min_length=5)


class DeprecateAction(BaseModel):
    reason: str = Field(..., min_length=5)
    successor_contract_id: Optional[str] = None


class IncidentUpdate(BaseModel):
    status: IncidentStatus
    resolution_notes: Optional[str] = None
    root_cause: Optional[str] = None


class DraftCreate(BaseModel):
    work_item_id: str
    work_item_url: str
    work_item_type: Optional[str] = None
    ado_project: Optional[str] = None
    ado_area_path: Optional[str] = None
    requester_upn: str


# ──── Response Models ────

class ContractSummary(BaseModel):
    contract_id: str
    contract_name: str
    domain: str
    data_product: Optional[str]
    status: ContractStatus
    owner_group_name: Optional[str]
    current_version: Optional[int]
    object_count: int = 0
    created_by: str
    created_at: datetime
    updated_at: Optional[datetime]


class ContractDetail(BaseModel):
    contract_id: str
    contract_name: str
    domain: str
    data_product: Optional[str]
    purpose: Optional[str]
    status: ContractStatus
    current_version_id: Optional[str]
    owner_group_id: str
    owner_group_name: Optional[str]
    created_by: str
    created_at: datetime
    updated_at: Optional[datetime]
    approved_by: Optional[str]
    approved_at: Optional[datetime]
    activated_at: Optional[datetime]
    deprecated_at: Optional[datetime]
    deprecated_reason: Optional[str]


class APIResponse(BaseModel):
    status: str = "ok"
    data: Optional[dict | list] = None
    meta: Optional[dict] = None


class APIError(BaseModel):
    status: str = "error"
    error: dict
    meta: Optional[dict] = None
