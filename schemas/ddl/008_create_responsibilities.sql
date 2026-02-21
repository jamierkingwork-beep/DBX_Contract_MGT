-- responsibilities: Role assignments beyond owner group
CREATE TABLE IF NOT EXISTS governance.data_contracts.responsibilities (
    responsibility_id   STRING          NOT NULL    COMMENT 'PK — UUID',
    contract_id         STRING          NOT NULL    COMMENT 'FK → contracts',
    role                STRING          NOT NULL    COMMENT 'OWNER | STEWARD | CONSUMER | APPROVER | SUPPORT',
    principal_type      STRING          NOT NULL    COMMENT 'GROUP | USER',
    principal_id        STRING          NOT NULL    COMMENT 'Entra object ID',
    principal_name      STRING                      COMMENT 'Display name (denormalized)',
    assigned_at         TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    assigned_by         STRING          NOT NULL,
    CONSTRAINT pk_responsibilities PRIMARY KEY (responsibility_id)
)
USING DELTA
COMMENT 'Contract role assignments — group-first, individual-second'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true'
);
