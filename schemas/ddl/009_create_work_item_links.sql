-- work_item_links: Bidirectional link between contracts and ADO work items
CREATE TABLE IF NOT EXISTS governance.data_contracts.work_item_links (
    link_id             STRING          NOT NULL    COMMENT 'PK — UUID',
    contract_id         STRING          NOT NULL    COMMENT 'FK → contracts',
    work_item_id        STRING          NOT NULL    COMMENT 'ADO work item ID',
    work_item_url       STRING          NOT NULL    COMMENT 'Full ADO URL',
    work_item_type      STRING                      COMMENT 'USER_STORY | TASK | BUG | FEATURE',
    ado_project         STRING                      COMMENT 'ADO project name',
    ado_area_path       STRING                      COMMENT 'ADO area path for prefill context',
    link_direction      STRING          NOT NULL    DEFAULT 'INITIATED_BY' COMMENT 'INITIATED_BY | REFERENCED_IN',
    created_at          TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    CONSTRAINT pk_work_item_links PRIMARY KEY (link_id)
)
USING DELTA
COMMENT 'Links between data contracts and Azure DevOps work items'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true'
);
