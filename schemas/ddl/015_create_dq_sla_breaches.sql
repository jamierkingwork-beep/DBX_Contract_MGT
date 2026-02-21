-- dq_sla_breaches: Raised when an incident exceeds SLA escalation time
CREATE TABLE IF NOT EXISTS governance.data_contracts.dq_sla_breaches (
    breach_id           STRING          NOT NULL    COMMENT 'PK — UUID',
    incident_id         STRING          NOT NULL    COMMENT 'FK → dq_incidents',
    sla_id              STRING                      COMMENT 'FK → sla_definitions',
    contract_id         STRING          NOT NULL    COMMENT 'FK → contracts',
    breach_type         STRING          NOT NULL    COMMENT 'FRESHNESS | RESOLUTION_TIME | AVAILABILITY',
    expected_value      STRING          NOT NULL    COMMENT 'SLA target',
    actual_value        STRING          NOT NULL    COMMENT 'Measured value at breach',
    escalation_tier     INT             NOT NULL    COMMENT '1=owner group, 2=manager, 3=domain lead',
    escalated_to        STRING          NOT NULL    COMMENT 'Entra UPN or group',
    breached_at         TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    resolved_at         TIMESTAMP,
    CONSTRAINT pk_dq_sla_breaches PRIMARY KEY (breach_id)
)
USING DELTA
COMMENT 'SLA breaches with escalation tier tracking'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true'
);
