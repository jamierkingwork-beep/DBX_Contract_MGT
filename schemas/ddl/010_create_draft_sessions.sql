-- draft_sessions: Tracks draft lifecycle including LLM prefill
CREATE TABLE IF NOT EXISTS governance.data_contracts.draft_sessions (
    draft_id            STRING          NOT NULL    COMMENT 'PK — UUID',
    contract_id         STRING          NOT NULL    COMMENT 'FK → contracts',
    work_item_id        STRING                      COMMENT 'ADO work item ID (if ADO-initiated)',
    initiated_by        STRING          NOT NULL    COMMENT 'ADO_HOOK | MANUAL',
    prefill_status      STRING          NOT NULL    DEFAULT 'NOT_STARTED' COMMENT 'NOT_STARTED | IN_PROGRESS | COMPLETED | FAILED',
    prefill_input_hash  STRING                      COMMENT 'SHA-256 of LLM inputs for idempotency',
    prefill_response_id STRING                      COMMENT 'FK → llm_call_log.call_id',
    requester_upn       STRING          NOT NULL    COMMENT 'Person invited to complete draft',
    submitted_at        TIMESTAMP                   COMMENT 'When requester submitted for approval',
    created_at          TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    updated_at          TIMESTAMP,
    CONSTRAINT pk_draft_sessions PRIMARY KEY (draft_id)
)
USING DELTA
COMMENT 'Draft session tracking — links ADO triggers to contract creation + LLM prefill'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true',
    'delta.autoOptimize.autoCompact' = 'true'
);
