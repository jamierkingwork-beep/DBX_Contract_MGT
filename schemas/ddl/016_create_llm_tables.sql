-- llm_prompt_registry: Approved prompt templates
CREATE TABLE IF NOT EXISTS governance.data_contracts.llm_prompt_registry (
    prompt_id           STRING          NOT NULL    COMMENT 'PK — UUID',
    prompt_name         STRING          NOT NULL    COMMENT 'e.g. contract_prefill_v1',
    prompt_template     STRING          NOT NULL    COMMENT 'Template text with {{placeholders}}',
    model_id            STRING          NOT NULL    COMMENT 'e.g. databricks-dbrx-instruct',
    model_version       STRING,
    max_tokens          INT             NOT NULL    DEFAULT 4096,
    temperature         DECIMAL(3,2)    NOT NULL    DEFAULT 0.20,
    approved_by         STRING,
    approved_at         TIMESTAMP,
    is_active           BOOLEAN         NOT NULL    DEFAULT FALSE,
    created_at          TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    CONSTRAINT pk_llm_prompt_registry PRIMARY KEY (prompt_id)
)
USING DELTA
COMMENT 'Registered and approved LLM prompt templates for contract prefill'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true'
);

-- llm_call_log: Every LLM invocation is logged
CREATE TABLE IF NOT EXISTS governance.data_contracts.llm_call_log (
    call_id             STRING          NOT NULL    COMMENT 'PK — UUID',
    prompt_id           STRING          NOT NULL    COMMENT 'FK → llm_prompt_registry',
    draft_id            STRING                      COMMENT 'FK → draft_sessions',
    input_tokens        INT,
    output_tokens       INT,
    input_hash          STRING                      COMMENT 'SHA-256 of redacted input',
    output_hash         STRING                      COMMENT 'SHA-256 of output',
    latency_ms          INT,
    status              STRING          NOT NULL    COMMENT 'SUCCESS | ERROR | TIMEOUT',
    error_message       STRING,
    caller_upn          STRING          NOT NULL,
    caller_ip           STRING,
    called_at           TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    CONSTRAINT pk_llm_call_log PRIMARY KEY (call_id)
)
USING DELTA
COMMENT 'Audit log for all LLM invocations — no raw payloads (see llm_raw_payloads)'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true'
);

-- llm_raw_payloads: Restricted table for raw LLM I/O
-- Column-level ACLs: only governance admins can read
CREATE TABLE IF NOT EXISTS governance.data_contracts.llm_raw_payloads (
    call_id             STRING          NOT NULL    COMMENT 'FK → llm_call_log',
    redacted_input      STRING          NOT NULL    COMMENT 'Prompt after PII redaction',
    raw_output          STRING          NOT NULL    COMMENT 'LLM response text',
    created_at          TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    CONSTRAINT pk_llm_raw_payloads PRIMARY KEY (call_id)
)
USING DELTA
COMMENT 'RESTRICTED — Raw LLM prompts and responses. Access limited to governance admins.'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true'
);
