-- dq_rules: Data quality rules attached to contracts
CREATE TABLE IF NOT EXISTS governance.data_contracts.dq_rules (
    rule_id             STRING          NOT NULL    COMMENT 'PK — UUID',
    contract_id         STRING          NOT NULL    COMMENT 'FK → contracts',
    version_id          STRING          NOT NULL    COMMENT 'FK → contract_versions',
    object_id           STRING          NOT NULL    COMMENT 'FK → contracted_objects',
    rule_name           STRING          NOT NULL    COMMENT 'e.g. not_null_customer_id',
    rule_type           STRING          NOT NULL    COMMENT 'NOT_NULL | UNIQUE | RANGE | REGEX | CUSTOM_SQL | REFERENTIAL | FRESHNESS',
    rule_expression     STRING          NOT NULL    COMMENT 'SQL expression — use {fqn} placeholder',
    severity            STRING          NOT NULL    COMMENT 'CRITICAL | WARNING | INFO',
    threshold_pct       DECIMAL(5,2)    NOT NULL    DEFAULT 0.00   COMMENT 'Acceptable failure % (0.00 = zero tolerance)',
    is_blocking         BOOLEAN         NOT NULL    DEFAULT FALSE  COMMENT 'If TRUE, failure triggers quarantine',
    ai_suggested        BOOLEAN         NOT NULL    DEFAULT FALSE,
    confirmed_by        STRING,
    confirmed_at        TIMESTAMP,
    enabled             BOOLEAN         NOT NULL    DEFAULT TRUE,
    created_at          TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    CONSTRAINT pk_dq_rules PRIMARY KEY (rule_id)
)
USING DELTA
COMMENT 'DQ rules tied to data contracts — SQL expressions evaluated at runtime'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true'
);
