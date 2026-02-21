# 2. Contract Specification — Machine-Readable Format

Every contract version stores a `contract_spec` JSON blob in `contract_versions.contract_spec`.
This is the single source of truth for what the contract declares.

---

## 2.1 Example `contract_spec` (JSON)

```json
{
  "$schema": "governance/data_contracts/contract_spec/v1",
  "spec_version": "1.0",
  "contract_id": "dc-550e8400-e29b-41d4-a716-446655440000",
  "contract_name": "Customer 360 Gold Contract",
  "version_number": 2,
  "domain": "Customer",
  "data_product": "Customer 360",
  "purpose": "Defines the schema, quality, and freshness guarantees for the gold-layer Customer 360 table consumed by downstream analytics and ML models.",
  "status": "ACTIVE",

  "ownership": {
    "owner_group_id": "aad-group-id-12345",
    "owner_group_name": "Data Engineering - Customer Domain",
    "steward_group_id": "aad-group-id-67890",
    "steward_group_name": "Data Governance - Customer"
  },

  "contracted_objects": [
    {
      "asset_fqn": "prod_catalog.gold.customer_360",
      "asset_type": "TABLE",
      "medallion_layer": "GOLD",
      "description": "Unified customer dimension table with latest attributes."
    },
    {
      "asset_fqn": "prod_catalog.gold.customer_360_history",
      "asset_type": "TABLE",
      "medallion_layer": "GOLD",
      "description": "SCD Type 2 history of customer attributes."
    }
  ],

  "schema_expectations": [
    {
      "object_fqn": "prod_catalog.gold.customer_360",
      "columns": [
        {
          "column_name": "customer_id",
          "data_type": "BIGINT",
          "is_nullable": false,
          "is_primary_key": true,
          "description": "Enterprise customer identifier",
          "classification": "PUBLIC"
        },
        {
          "column_name": "email",
          "data_type": "STRING",
          "is_nullable": true,
          "is_primary_key": false,
          "description": "Primary email address",
          "classification": "PII"
        },
        {
          "column_name": "first_name",
          "data_type": "STRING",
          "is_nullable": false,
          "is_primary_key": false,
          "description": "Customer first name",
          "classification": "PII"
        },
        {
          "column_name": "lifetime_value",
          "data_type": "DECIMAL(18,2)",
          "is_nullable": true,
          "is_primary_key": false,
          "description": "Calculated LTV in GBP",
          "classification": "SENSITIVE"
        },
        {
          "column_name": "last_updated_at",
          "data_type": "TIMESTAMP",
          "is_nullable": false,
          "is_primary_key": false,
          "description": "Row-level update timestamp for freshness tracking",
          "classification": "PUBLIC"
        }
      ]
    }
  ],

  "quality_rules": [
    {
      "rule_name": "pk_unique_customer_id",
      "rule_type": "UNIQUE",
      "object_fqn": "prod_catalog.gold.customer_360",
      "rule_expression": "SELECT customer_id, COUNT(*) AS cnt FROM prod_catalog.gold.customer_360 GROUP BY customer_id HAVING cnt > 1",
      "severity": "CRITICAL",
      "threshold_pct": 0.0,
      "is_blocking": true,
      "description": "Customer ID must be unique — zero duplicates allowed."
    },
    {
      "rule_name": "not_null_first_name",
      "rule_type": "NOT_NULL",
      "object_fqn": "prod_catalog.gold.customer_360",
      "rule_expression": "SELECT * FROM prod_catalog.gold.customer_360 WHERE first_name IS NULL",
      "severity": "WARNING",
      "threshold_pct": 1.0,
      "is_blocking": false,
      "description": "First name should be populated; up to 1% null is acceptable."
    },
    {
      "rule_name": "email_format_check",
      "rule_type": "REGEX",
      "object_fqn": "prod_catalog.gold.customer_360",
      "rule_expression": "SELECT * FROM prod_catalog.gold.customer_360 WHERE email IS NOT NULL AND email NOT RLIKE '^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\\\\.[A-Za-z]{2,}$'",
      "severity": "WARNING",
      "threshold_pct": 0.5,
      "is_blocking": false,
      "description": "Emails must match standard format."
    },
    {
      "rule_name": "freshness_last_updated",
      "rule_type": "FRESHNESS",
      "object_fqn": "prod_catalog.gold.customer_360",
      "rule_expression": "SELECT CASE WHEN MAX(last_updated_at) < current_timestamp() - INTERVAL 120 MINUTES THEN 1 ELSE 0 END AS stale FROM prod_catalog.gold.customer_360",
      "severity": "CRITICAL",
      "threshold_pct": 0.0,
      "is_blocking": false,
      "description": "Table must be refreshed within the last 2 hours."
    }
  ],

  "sla": [
    {
      "sla_type": "FRESHNESS",
      "metric": "max_staleness_minutes",
      "target_value": "120",
      "measurement_window": "DAILY",
      "escalation_minutes": 30
    },
    {
      "sla_type": "AVAILABILITY",
      "metric": "uptime_pct",
      "target_value": "99.5",
      "measurement_window": "MONTHLY",
      "escalation_minutes": 60
    }
  ],

  "work_items": [
    {
      "work_item_id": "ADO-12345",
      "work_item_url": "https://dev.azure.com/org/project/_workitems/edit/12345",
      "work_item_type": "USER_STORY",
      "ado_project": "DataPlatform",
      "ado_area_path": "DataPlatform\\Customer\\Ingestion"
    }
  ],

  "metadata": {
    "created_at": "2026-01-15T10:30:00Z",
    "created_by": "jane.doe@company.com",
    "approved_by": "john.smith@company.com",
    "approved_at": "2026-01-16T14:00:00Z",
    "tags": ["customer", "gold", "pii", "critical"]
  }
}
```

---

## 2.2 YAML Equivalent (for human-authored contracts)

```yaml
$schema: governance/data_contracts/contract_spec/v1
spec_version: "1.0"
contract_id: dc-550e8400-e29b-41d4-a716-446655440000
contract_name: Customer 360 Gold Contract
version_number: 2
domain: Customer
data_product: Customer 360
purpose: >
  Defines the schema, quality, and freshness guarantees for the
  gold-layer Customer 360 table.
status: ACTIVE

ownership:
  owner_group_id: aad-group-id-12345
  owner_group_name: "Data Engineering - Customer Domain"
  steward_group_id: aad-group-id-67890
  steward_group_name: "Data Governance - Customer"

contracted_objects:
  - asset_fqn: prod_catalog.gold.customer_360
    asset_type: TABLE
    medallion_layer: GOLD
    description: Unified customer dimension table

schema_expectations:
  - object_fqn: prod_catalog.gold.customer_360
    columns:
      - column_name: customer_id
        data_type: BIGINT
        is_nullable: false
        is_primary_key: true
        classification: PUBLIC

quality_rules:
  - rule_name: pk_unique_customer_id
    rule_type: UNIQUE
    severity: CRITICAL
    threshold_pct: 0.0
    is_blocking: true

sla:
  - sla_type: FRESHNESS
    metric: max_staleness_minutes
    target_value: "120"
    measurement_window: DAILY
    escalation_minutes: 30
```

---

## 2.3 Spec Versioning Strategy

- The `$schema` field points to a spec version (e.g., `v1`, `v2`).
- Breaking changes to the spec format increment the schema version.
- A migration function converts `v1` specs to `v2` when needed.
- The backend validates incoming specs against the active schema version before persisting.
- `spec_version` in the JSON is informational; the `$schema` URI is authoritative.

---

## 2.4 AI-Suggested Fields

When the LLM prefills a contract_spec, each suggestion is annotated:

```json
{
  "column_name": "email",
  "data_type": "STRING",
  "is_nullable": true,
  "_ai_suggested": true,
  "_ai_confidence": 0.92,
  "_ai_source": "inferred from UC INFORMATION_SCHEMA + ADO work item description"
}
```

The `_ai_*` fields are stripped from the final `contract_spec` once a human
confirms or edits the value.  Until confirmed, the UI renders these fields
with an "AI Suggested" badge.
