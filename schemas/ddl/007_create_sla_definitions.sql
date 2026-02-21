-- sla_definitions: Freshness, availability, response-time SLAs
CREATE TABLE IF NOT EXISTS governance.data_contracts.sla_definitions (
    sla_id              STRING          NOT NULL    COMMENT 'PK — UUID',
    contract_id         STRING          NOT NULL    COMMENT 'FK → contracts',
    object_id           STRING                      COMMENT 'FK → contracted_objects (NULL = contract-level)',
    sla_type            STRING          NOT NULL    COMMENT 'FRESHNESS | AVAILABILITY | RESPONSE_TIME',
    metric              STRING          NOT NULL    COMMENT 'e.g. max_staleness_minutes, uptime_pct',
    target_value        STRING          NOT NULL    COMMENT 'e.g. 60, 99.9',
    measurement_window  STRING          NOT NULL    COMMENT 'DAILY | WEEKLY | MONTHLY',
    escalation_minutes  INT             NOT NULL    DEFAULT 60 COMMENT 'Minutes before SLA breach escalation fires',
    created_at          TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    CONSTRAINT pk_sla_definitions PRIMARY KEY (sla_id)
)
USING DELTA
COMMENT 'SLA targets for data contracts — freshness, availability, response time'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true'
);
