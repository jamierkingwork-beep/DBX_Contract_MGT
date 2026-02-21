-- notification_config: Per-group webhook/channel mapping
CREATE TABLE IF NOT EXISTS governance.data_contracts.notification_config (
    config_id           STRING          NOT NULL    COMMENT 'PK — UUID',
    owner_group_id      STRING          NOT NULL    COMMENT 'Entra group ID',
    channel_type        STRING          NOT NULL    COMMENT 'TEAMS_WEBHOOK | EMAIL | LOGIC_APP',
    channel_target      STRING          NOT NULL    COMMENT 'Webhook URL or email (encrypted/KV reference)',
    severity_filter     STRING          NOT NULL    DEFAULT 'ALL' COMMENT 'ALL | CRITICAL | WARNING',
    is_active           BOOLEAN         NOT NULL    DEFAULT TRUE,
    created_at          TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    updated_at          TIMESTAMP,
    CONSTRAINT pk_notification_config PRIMARY KEY (config_id)
)
USING DELTA
COMMENT 'Notification channel configuration per owner group'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true'
);

-- idempotency_keys: For API idempotency support
CREATE TABLE IF NOT EXISTS governance.data_contracts.idempotency_keys (
    idempotency_key     STRING          NOT NULL    COMMENT 'PK — client-provided UUID',
    payload_hash        STRING          NOT NULL    COMMENT 'SHA-256 of request payload',
    response_body       STRING          NOT NULL    COMMENT 'Stored response JSON',
    http_status         INT             NOT NULL,
    created_at          TIMESTAMP       NOT NULL    DEFAULT current_timestamp(),
    expires_at          TIMESTAMP       NOT NULL    COMMENT 'created_at + 24 hours',
    CONSTRAINT pk_idempotency_keys PRIMARY KEY (idempotency_key)
)
USING DELTA
COMMENT 'API idempotency key store — auto-cleaned after 24h'
TBLPROPERTIES (
    'delta.autoOptimize.optimizeWrite' = 'true'
);
