-- dq_rule_runs: One row per DQ execution batch
CREATE TABLE IF NOT EXISTS governance.data_contracts.dq_rule_runs (
    run_id              STRING          NOT NULL    COMMENT 'PK — UUID',
    contract_id         STRING          NOT NULL    COMMENT 'FK → contracts',
    version_id          STRING          NOT NULL    COMMENT 'FK → contract_versions',
    triggered_by        STRING          NOT NULL    COMMENT 'SCHEDULED | MANUAL | PIPELINE',
    warehouse_id        STRING                      COMMENT 'SQL Warehouse used',
    started_at          TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    completed_at        TIMESTAMP,
    status              STRING          NOT NULL    DEFAULT 'RUNNING' COMMENT 'RUNNING | COMPLETED | FAILED',
    total_rules         INT             NOT NULL    DEFAULT 0,
    passed_rules        INT             NOT NULL    DEFAULT 0,
    failed_rules        INT             NOT NULL    DEFAULT 0,
    CONSTRAINT pk_dq_rule_runs PRIMARY KEY (run_id)
)
USING DELTA
COMMENT 'DQ execution runs — one per contract evaluation batch'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true'
);
