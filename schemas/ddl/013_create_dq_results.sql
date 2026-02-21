-- dq_results: One row per rule evaluation within a run
CREATE TABLE IF NOT EXISTS governance.data_contracts.dq_results (
    result_id           STRING          NOT NULL    COMMENT 'PK — UUID',
    run_id              STRING          NOT NULL    COMMENT 'FK → dq_rule_runs',
    rule_id             STRING          NOT NULL    COMMENT 'FK → dq_rules',
    contract_id         STRING          NOT NULL    COMMENT 'FK → contracts',
    object_id           STRING          NOT NULL    COMMENT 'FK → contracted_objects',
    asset_fqn           STRING          NOT NULL    COMMENT 'Denormalized for query speed',
    passed              BOOLEAN         NOT NULL,
    actual_value        STRING                      COMMENT 'e.g. failure count, % null',
    threshold_value     STRING                      COMMENT 'From rule definition',
    failure_row_count   BIGINT                      DEFAULT 0,
    total_row_count     BIGINT                      DEFAULT 0,
    failure_pct         DECIMAL(7,4)                DEFAULT 0.0,
    details             STRING                      COMMENT 'JSON with sample failures (PII redacted)',
    evaluated_at        TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    CONSTRAINT pk_dq_results PRIMARY KEY (result_id)
)
USING DELTA
COMMENT 'Individual DQ rule evaluation results'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true'
);
