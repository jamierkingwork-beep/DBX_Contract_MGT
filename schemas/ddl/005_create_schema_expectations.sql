-- schema_expectations: Column-level expectations per contracted object
CREATE TABLE IF NOT EXISTS governance.data_contracts.schema_expectations (
    expectation_id      STRING          NOT NULL    COMMENT 'PK — UUID',
    object_id           STRING          NOT NULL    COMMENT 'FK → contracted_objects',
    contract_id         STRING          NOT NULL    COMMENT 'FK → contracts',
    column_name         STRING          NOT NULL,
    data_type           STRING          NOT NULL    COMMENT 'Expected Spark SQL type',
    is_nullable         BOOLEAN         NOT NULL    DEFAULT TRUE,
    is_primary_key      BOOLEAN         NOT NULL    DEFAULT FALSE,
    description         STRING                      COMMENT 'Business glossary definition',
    classification      STRING                      COMMENT 'PII | SENSITIVE | PUBLIC | INTERNAL | RESTRICTED',
    ai_suggested        BOOLEAN         NOT NULL    DEFAULT FALSE,
    confirmed_by        STRING                      COMMENT 'UPN — NULL if still AI-suggested',
    confirmed_at        TIMESTAMP,
    CONSTRAINT pk_schema_expectations PRIMARY KEY (expectation_id)
)
USING DELTA
COMMENT 'Column-level schema expectations for contracted objects'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true'
);
