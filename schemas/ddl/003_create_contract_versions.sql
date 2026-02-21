-- contract_versions: Immutable snapshot per version
CREATE TABLE IF NOT EXISTS governance.data_contracts.contract_versions (
    version_id          STRING          NOT NULL    COMMENT 'PK — UUID v4',
    contract_id         STRING          NOT NULL    COMMENT 'FK → contracts',
    version_number      INT             NOT NULL    COMMENT 'Monotonically increasing per contract',
    contract_spec       STRING          NOT NULL    COMMENT 'Full JSON contract specification',
    change_summary      STRING                      COMMENT 'Human-readable diff note',
    status_at_creation  STRING          NOT NULL    COMMENT 'Status when this version was created',
    created_by          STRING          NOT NULL,
    created_at          TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    CONSTRAINT pk_contract_versions PRIMARY KEY (version_id)
)
USING DELTA
COMMENT 'Immutable contract version snapshots with full contract_spec JSON'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true'
);
