# 1. Lakehouse Data Model — Unity Catalog Tables

All tables reside in **`governance.data_contracts`** schema.
Delta format, managed tables, ADLS-backed.
All tables include `_loaded_at TIMESTAMP DEFAULT current_timestamp()`.

---

## 1.1 `contracts`

The root entity.  One row per logical contract (not per version).

| Column | Type | Notes |
|--------|------|-------|
| `contract_id` | `STRING` | **PK**. UUID v4. |
| `contract_name` | `STRING` | Human-readable, unique within domain. |
| `domain` | `STRING` | Business domain (e.g., "Finance", "Marketing"). |
| `data_product` | `STRING` | Logical data product name. |
| `purpose` | `STRING` | Free-text description. |
| `status` | `STRING` | Enum: `DRAFT_PENDING_REQUESTER`, `PENDING_APPROVAL`, `APPROVED`, `ACTIVE`, `DEPRECATED`, `REJECTED`. |
| `current_version_id` | `STRING` | FK → `contract_versions.version_id`. |
| `owner_group_id` | `STRING` | Entra group object ID. **Primary owner.** |
| `owner_group_name` | `STRING` | Denormalized display name. |
| `created_by` | `STRING` | Entra user UPN. |
| `created_at` | `TIMESTAMP` | |
| `updated_by` | `STRING` | |
| `updated_at` | `TIMESTAMP` | |
| `approved_by` | `STRING` | UPN of approver (NULL until approved). |
| `approved_at` | `TIMESTAMP` | |
| `activated_at` | `TIMESTAMP` | When stamping completed. |
| `deprecated_at` | `TIMESTAMP` | |
| `deprecated_reason` | `STRING` | |

**Indexes / Z-ORDER:** `domain`, `data_product`, `status`, `owner_group_id`.

---

## 1.2 `contract_versions`

Immutable snapshot per version.  The `contract_spec` column holds the
full machine-readable contract.

| Column | Type | Notes |
|--------|------|-------|
| `version_id` | `STRING` | **PK**. UUID v4. |
| `contract_id` | `STRING` | FK → `contracts`. |
| `version_number` | `INT` | Monotonically increasing per contract. |
| `contract_spec` | `STRING` | JSON blob — full contract definition. |
| `change_summary` | `STRING` | Human-readable diff note. |
| `status_at_creation` | `STRING` | Status when this version was created. |
| `created_by` | `STRING` | |
| `created_at` | `TIMESTAMP` | |

**Constraint:** `UNIQUE (contract_id, version_number)`.

---

## 1.3 `contracted_objects`

Objects covered by a contract.  One row per UC asset per contract version.

| Column | Type | Notes |
|--------|------|-------|
| `object_id` | `STRING` | **PK**. UUID v4. |
| `contract_id` | `STRING` | FK → `contracts`. |
| `version_id` | `STRING` | FK → `contract_versions`. |
| `asset_fqn` | `STRING` | Fully-qualified UC name: `catalog.schema.table` or `catalog.schema.view`. |
| `asset_type` | `STRING` | `TABLE`, `VIEW`, `FILE_PATH`, `API_ENDPOINT`. |
| `medallion_layer` | `STRING` | `BRONZE`, `SILVER`, `GOLD`, or NULL. |
| `description` | `STRING` | |
| `created_at` | `TIMESTAMP` | |

**Index / Z-ORDER:** `asset_fqn`, `contract_id`.

---

## 1.4 `schema_expectations`

Column-level expectations per contracted object.

| Column | Type | Notes |
|--------|------|-------|
| `expectation_id` | `STRING` | **PK**. UUID. |
| `object_id` | `STRING` | FK → `contracted_objects`. |
| `contract_id` | `STRING` | FK → `contracts`. |
| `column_name` | `STRING` | |
| `data_type` | `STRING` | Expected Spark SQL type. |
| `is_nullable` | `BOOLEAN` | |
| `is_primary_key` | `BOOLEAN` | |
| `description` | `STRING` | Business glossary definition. |
| `classification` | `STRING` | `PII`, `SENSITIVE`, `PUBLIC`, etc. |
| `ai_suggested` | `BOOLEAN` | TRUE if LLM-prefilled and not yet confirmed. |
| `confirmed_by` | `STRING` | UPN, NULL if still AI-suggested. |
| `confirmed_at` | `TIMESTAMP` | |

---

## 1.5 `dq_rules`

Data quality rules attached to a contract.

| Column | Type | Notes |
|--------|------|-------|
| `rule_id` | `STRING` | **PK**. UUID. |
| `contract_id` | `STRING` | FK → `contracts`. |
| `version_id` | `STRING` | FK → `contract_versions`. |
| `object_id` | `STRING` | FK → `contracted_objects`. |
| `rule_name` | `STRING` | e.g., `not_null_customer_id`. |
| `rule_type` | `STRING` | `NOT_NULL`, `UNIQUE`, `RANGE`, `REGEX`, `CUSTOM_SQL`, `REFERENTIAL`, `FRESHNESS`. |
| `rule_expression` | `STRING` | SQL expression returning failing rows or boolean. |
| `severity` | `STRING` | `CRITICAL`, `WARNING`, `INFO`. |
| `threshold_pct` | `DECIMAL(5,2)` | Acceptable failure % (0.00 = zero tolerance). |
| `is_blocking` | `BOOLEAN` | If TRUE, failure triggers quarantine. |
| `ai_suggested` | `BOOLEAN` | |
| `confirmed_by` | `STRING` | |
| `confirmed_at` | `TIMESTAMP` | |
| `enabled` | `BOOLEAN` | Can be toggled without new version. |
| `created_at` | `TIMESTAMP` | |

---

## 1.6 `sla_definitions`

Freshness, availability, and response-time SLAs.

| Column | Type | Notes |
|--------|------|-------|
| `sla_id` | `STRING` | **PK**. UUID. |
| `contract_id` | `STRING` | FK → `contracts`. |
| `object_id` | `STRING` | FK → `contracted_objects` (nullable for contract-level SLAs). |
| `sla_type` | `STRING` | `FRESHNESS`, `AVAILABILITY`, `RESPONSE_TIME`. |
| `metric` | `STRING` | e.g., `max_staleness_minutes`, `uptime_pct`. |
| `target_value` | `STRING` | e.g., `60`, `99.9`. |
| `measurement_window` | `STRING` | `DAILY`, `WEEKLY`, `MONTHLY`. |
| `escalation_minutes` | `INT` | Minutes before SLA is breached and escalation fires. |
| `created_at` | `TIMESTAMP` | |

---

## 1.7 `responsibilities`

Role assignments beyond owner group.

| Column | Type | Notes |
|--------|------|-------|
| `responsibility_id` | `STRING` | **PK**. UUID. |
| `contract_id` | `STRING` | FK → `contracts`. |
| `role` | `STRING` | `OWNER`, `STEWARD`, `CONSUMER`, `APPROVER`, `SUPPORT`. |
| `principal_type` | `STRING` | `GROUP` or `USER`. |
| `principal_id` | `STRING` | Entra object ID. |
| `principal_name` | `STRING` | Display name (denormalized). |
| `assigned_at` | `TIMESTAMP` | |
| `assigned_by` | `STRING` | |

---

## 1.8 `work_item_links`

Bidirectional link between contracts and ADO work items.

| Column | Type | Notes |
|--------|------|-------|
| `link_id` | `STRING` | **PK**. UUID. |
| `contract_id` | `STRING` | FK → `contracts`. |
| `work_item_id` | `STRING` | ADO work item ID. |
| `work_item_url` | `STRING` | Full ADO URL. |
| `work_item_type` | `STRING` | `USER_STORY`, `TASK`, `BUG`, `FEATURE`, etc. |
| `ado_project` | `STRING` | ADO project name. |
| `ado_area_path` | `STRING` | For prefill context. |
| `link_direction` | `STRING` | `INITIATED_BY` or `REFERENCED_IN`. |
| `created_at` | `TIMESTAMP` | |

---

## 1.9 `draft_sessions`

Tracks the lifecycle of a draft, including LLM prefill attempts.

| Column | Type | Notes |
|--------|------|-------|
| `draft_id` | `STRING` | **PK**. UUID. |
| `contract_id` | `STRING` | FK → `contracts` (assigned when draft is created). |
| `work_item_id` | `STRING` | ADO work item ID (if ADO-initiated). |
| `initiated_by` | `STRING` | `ADO_HOOK` or `MANUAL`. |
| `prefill_status` | `STRING` | `NOT_STARTED`, `IN_PROGRESS`, `COMPLETED`, `FAILED`. |
| `prefill_input_hash` | `STRING` | SHA-256 of inputs sent to LLM (for idempotency). |
| `prefill_response_id` | `STRING` | FK → `llm_call_log.call_id`. |
| `requester_upn` | `STRING` | Person invited to complete draft. |
| `submitted_at` | `TIMESTAMP` | When requester submitted for approval. |
| `created_at` | `TIMESTAMP` | |
| `updated_at` | `TIMESTAMP` | |

---

## 1.10 `audit_log`

Append-only log of every state change.

| Column | Type | Notes |
|--------|------|-------|
| `log_id` | `STRING` | **PK**. UUID. |
| `entity_type` | `STRING` | `CONTRACT`, `DRAFT`, `DQ_RUN`, `INCIDENT`, `STAMP`, etc. |
| `entity_id` | `STRING` | PK of the entity. |
| `action` | `STRING` | `CREATED`, `STATUS_CHANGED`, `APPROVED`, `STAMPED`, `RULE_TOGGLED`, etc. |
| `old_value` | `STRING` | JSON of previous state (nullable). |
| `new_value` | `STRING` | JSON of new state. |
| `actor_upn` | `STRING` | Entra UPN or `SYSTEM`. |
| `actor_ip` | `STRING` | Source IP (from request context). |
| `correlation_id` | `STRING` | Links related actions across systems. |
| `work_item_id` | `STRING` | For end-to-end traceability. |
| `timestamp` | `TIMESTAMP` | |

**Partition:** `DATE(timestamp)`.

---

## 1.11 DQ Execution Tables

### `dq_rule_runs`

One row per DQ execution batch.

| Column | Type | Notes |
|--------|------|-------|
| `run_id` | `STRING` | **PK**. UUID. |
| `contract_id` | `STRING` | FK. |
| `version_id` | `STRING` | FK. |
| `triggered_by` | `STRING` | `SCHEDULED`, `MANUAL`, `PIPELINE`. |
| `warehouse_id` | `STRING` | SQL Warehouse used. |
| `started_at` | `TIMESTAMP` | |
| `completed_at` | `TIMESTAMP` | |
| `status` | `STRING` | `RUNNING`, `COMPLETED`, `FAILED`. |
| `total_rules` | `INT` | |
| `passed_rules` | `INT` | |
| `failed_rules` | `INT` | |

### `dq_results`

One row per rule evaluation within a run.

| Column | Type | Notes |
|--------|------|-------|
| `result_id` | `STRING` | **PK**. UUID. |
| `run_id` | `STRING` | FK → `dq_rule_runs`. |
| `rule_id` | `STRING` | FK → `dq_rules`. |
| `contract_id` | `STRING` | FK. |
| `object_id` | `STRING` | FK → `contracted_objects`. |
| `asset_fqn` | `STRING` | Denormalized for query speed. |
| `passed` | `BOOLEAN` | |
| `actual_value` | `STRING` | e.g., failure count, % null. |
| `threshold_value` | `STRING` | From rule definition. |
| `failure_row_count` | `BIGINT` | |
| `total_row_count` | `BIGINT` | |
| `failure_pct` | `DECIMAL(7,4)` | |
| `details` | `STRING` | JSON with sample failures (redacted if PII). |
| `evaluated_at` | `TIMESTAMP` | |

### `dq_incidents`

Raised when a rule fails above threshold.

| Column | Type | Notes |
|--------|------|-------|
| `incident_id` | `STRING` | **PK**. UUID. |
| `result_id` | `STRING` | FK → `dq_results`. |
| `run_id` | `STRING` | FK → `dq_rule_runs`. |
| `contract_id` | `STRING` | FK. |
| `rule_id` | `STRING` | FK. |
| `asset_fqn` | `STRING` | |
| `severity` | `STRING` | From `dq_rules.severity`. |
| `owner_group_id` | `STRING` | Resolved from contract. |
| `status` | `STRING` | `OPEN`, `ACKNOWLEDGED`, `RESOLVED`, `FALSE_POSITIVE`. |
| `notification_sent_at` | `TIMESTAMP` | |
| `acknowledged_at` | `TIMESTAMP` | |
| `resolved_at` | `TIMESTAMP` | |
| `resolved_by` | `STRING` | |
| `resolution_notes` | `STRING` | |
| `created_at` | `TIMESTAMP` | |

### `dq_sla_breaches`

Raised when an incident exceeds SLA escalation time.

| Column | Type | Notes |
|--------|------|-------|
| `breach_id` | `STRING` | **PK**. UUID. |
| `incident_id` | `STRING` | FK → `dq_incidents`. |
| `sla_id` | `STRING` | FK → `sla_definitions`. |
| `contract_id` | `STRING` | FK. |
| `breach_type` | `STRING` | `FRESHNESS`, `RESOLUTION_TIME`, `AVAILABILITY`. |
| `expected_value` | `STRING` | SLA target. |
| `actual_value` | `STRING` | Measured value at breach. |
| `escalation_tier` | `INT` | 1 = owner group, 2 = manager, 3 = domain lead. |
| `escalated_to` | `STRING` | Entra UPN or group. |
| `breached_at` | `TIMESTAMP` | |
| `resolved_at` | `TIMESTAMP` | |

---

## 1.12 LLM Governance Tables

### `llm_prompt_registry`

Approved prompt templates.

| Column | Type | Notes |
|--------|------|-------|
| `prompt_id` | `STRING` | **PK**. UUID. |
| `prompt_name` | `STRING` | e.g., `contract_prefill_v1`. |
| `prompt_template` | `STRING` | Template text with `{{placeholders}}`. |
| `model_id` | `STRING` | e.g., `databricks-dbrx-instruct`. |
| `model_version` | `STRING` | |
| `max_tokens` | `INT` | |
| `temperature` | `DECIMAL(3,2)` | |
| `approved_by` | `STRING` | |
| `approved_at` | `TIMESTAMP` | |
| `is_active` | `BOOLEAN` | |
| `created_at` | `TIMESTAMP` | |

### `llm_call_log`

Every LLM invocation is logged.

| Column | Type | Notes |
|--------|------|-------|
| `call_id` | `STRING` | **PK**. UUID. |
| `prompt_id` | `STRING` | FK → `llm_prompt_registry`. |
| `draft_id` | `STRING` | FK → `draft_sessions` (nullable). |
| `input_tokens` | `INT` | |
| `output_tokens` | `INT` | |
| `input_hash` | `STRING` | SHA-256 of redacted input. |
| `output_hash` | `STRING` | SHA-256 of output. |
| `latency_ms` | `INT` | |
| `status` | `STRING` | `SUCCESS`, `ERROR`, `TIMEOUT`. |
| `error_message` | `STRING` | |
| `caller_upn` | `STRING` | |
| `caller_ip` | `STRING` | |
| `called_at` | `TIMESTAMP` | |

> **Note:** Raw prompts/responses are NOT stored in this table.
> They are stored in a separate restricted table (`llm_raw_payloads`)
> with column-level ACLs, accessible only to governance admins.

---

## Entity Relationship Summary

```
contracts 1──* contract_versions
contracts 1──* contracted_objects
contracts 1──* dq_rules
contracts 1──* sla_definitions
contracts 1──* responsibilities
contracts 1──* work_item_links
contracts 1──1 draft_sessions

contracted_objects 1──* schema_expectations
contracted_objects 1──* dq_rules (via object_id)

dq_rule_runs 1──* dq_results
dq_results 1──* dq_incidents
dq_incidents 1──* dq_sla_breaches

audit_log ──references──► all entities via (entity_type, entity_id)
llm_call_log ──references──► llm_prompt_registry, draft_sessions
```
