-- audit_log: Append-only log of every state change
CREATE TABLE IF NOT EXISTS governance.data_contracts.audit_log (
    log_id              STRING          NOT NULL    COMMENT 'PK — UUID',
    entity_type         STRING          NOT NULL    COMMENT 'CONTRACT | DRAFT | DQ_RUN | INCIDENT | STAMP | RULE | SLA',
    entity_id           STRING          NOT NULL    COMMENT 'PK of the entity',
    action              STRING          NOT NULL    COMMENT 'CREATED | STATUS_CHANGED | APPROVED | STAMPED | RULE_TOGGLED | etc.',
    old_value           STRING                      COMMENT 'JSON of previous state',
    new_value           STRING                      COMMENT 'JSON of new state',
    actor_upn           STRING          NOT NULL    COMMENT 'Entra UPN or SYSTEM',
    actor_ip            STRING                      COMMENT 'Source IP from request context',
    correlation_id      STRING                      COMMENT 'Links related actions across systems',
    work_item_id        STRING                      COMMENT 'For end-to-end traceability',
    timestamp           TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    CONSTRAINT pk_audit_log PRIMARY KEY (log_id)
)
USING DELTA
PARTITIONED BY (DATE(timestamp))
COMMENT 'Append-only audit trail for all data contract system events'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true',
    'delta.logRetentionDuration' = 'interval 2555 days'
);
