-- contracts: Root entity — one row per logical contract
CREATE TABLE IF NOT EXISTS governance.data_contracts.contracts (
    contract_id         STRING          NOT NULL    COMMENT 'PK — UUID v4',
    contract_name       STRING          NOT NULL    COMMENT 'Human-readable name, unique within domain',
    domain              STRING          NOT NULL    COMMENT 'Business domain',
    data_product        STRING                      COMMENT 'Logical data product name',
    purpose             STRING                      COMMENT 'Free-text description of the contract purpose',
    status              STRING          NOT NULL    COMMENT 'DRAFT_PENDING_REQUESTER | PENDING_APPROVAL | APPROVED | ACTIVE | DEPRECATED | REJECTED',
    current_version_id  STRING                      COMMENT 'FK → contract_versions.version_id',
    owner_group_id      STRING          NOT NULL    COMMENT 'Entra group object ID — primary owner',
    owner_group_name    STRING                      COMMENT 'Denormalized display name',
    created_by          STRING          NOT NULL    COMMENT 'Entra UPN',
    created_at          TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    updated_by          STRING,
    updated_at          TIMESTAMP,
    approved_by         STRING                      COMMENT 'UPN of approver',
    approved_at         TIMESTAMP,
    activated_at        TIMESTAMP,
    deprecated_at       TIMESTAMP,
    deprecated_reason   STRING,
    CONSTRAINT pk_contracts PRIMARY KEY (contract_id)
)
USING DELTA
COMMENT 'Data contracts — one row per logical contract'
TBLPROPERTIES (
    'delta.enableChangeDataFeed' = 'true',
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true'
);
