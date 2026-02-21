-- contracted_objects: UC assets covered by a contract
CREATE TABLE IF NOT EXISTS governance.data_contracts.contracted_objects (
    object_id           STRING          NOT NULL    COMMENT 'PK — UUID v4',
    contract_id         STRING          NOT NULL    COMMENT 'FK → contracts',
    version_id          STRING          NOT NULL    COMMENT 'FK → contract_versions',
    asset_fqn           STRING          NOT NULL    COMMENT 'Fully-qualified UC name: catalog.schema.table',
    asset_type          STRING          NOT NULL    COMMENT 'TABLE | VIEW | FILE_PATH | API_ENDPOINT',
    medallion_layer     STRING                      COMMENT 'BRONZE | SILVER | GOLD',
    description         STRING,
    created_at          TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    CONSTRAINT pk_contracted_objects PRIMARY KEY (object_id)
)
USING DELTA
COMMENT 'Objects (UC tables/views) covered by data contracts'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true'
);
