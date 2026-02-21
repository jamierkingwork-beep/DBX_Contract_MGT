-- dq_incidents: Raised when a rule fails above threshold
CREATE TABLE IF NOT EXISTS governance.data_contracts.dq_incidents (
    incident_id         STRING          NOT NULL    COMMENT 'PK — UUID',
    result_id           STRING          NOT NULL    COMMENT 'FK → dq_results',
    run_id              STRING          NOT NULL    COMMENT 'FK → dq_rule_runs',
    contract_id         STRING          NOT NULL    COMMENT 'FK → contracts',
    rule_id             STRING          NOT NULL    COMMENT 'FK → dq_rules',
    asset_fqn           STRING          NOT NULL,
    severity            STRING          NOT NULL    COMMENT 'From dq_rules.severity',
    owner_group_id      STRING          NOT NULL    COMMENT 'Resolved from contract',
    status              STRING          NOT NULL    DEFAULT 'OPEN' COMMENT 'OPEN | ACKNOWLEDGED | RESOLVED | FALSE_POSITIVE',
    notification_sent_at TIMESTAMP,
    acknowledged_at     TIMESTAMP,
    resolved_at         TIMESTAMP,
    resolved_by         STRING,
    resolution_notes    STRING,
    root_cause          STRING                      COMMENT 'UPSTREAM_DATA_ERROR | PIPELINE_FAILURE | SCHEMA_DRIFT | KNOWN_ISSUE | FALSE_POSITIVE | DATA_CORRECTED',
    created_at          TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    CONSTRAINT pk_dq_incidents PRIMARY KEY (incident_id)
)
USING DELTA
COMMENT 'DQ incidents — created when rule failures exceed threshold'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true'
);
