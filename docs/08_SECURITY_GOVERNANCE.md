# 8. Security & Governance

## 8.1 Identity & Access Management

### Entra ID SSO

| Component | Auth Mechanism |
|-----------|---------------|
| Databricks Workspace | Entra SSO (SAML/OIDC) |
| Databricks App | Inherits workspace SSO (OIDC token passthrough) |
| App API | Validates Databricks OIDC JWT → extracts Entra claims (UPN, groups) |
| ADO Service Hook | Shared secret (Key Vault-stored), IP allowlist |
| ADO REST API | Service Principal OAuth (Key Vault-stored client secret) |
| Entra Graph API | Service Principal with `GroupMember.Read.All` (minimum) |
| LLM Endpoint | Databricks token-scoped to Model Serving endpoint |
| Teams Webhook | Pre-shared webhook URL (Key Vault-stored) |

### RBAC Model

```
Entra Groups                         App Roles
─────────────                        ─────────
SG-DataContracts-Admin          ──►  Contract Admin (full access)
SG-DataContracts-Auditor        ──►  Governance Auditor (read-only all)
SG-DataContracts-DomainOwner-*  ──►  Domain Owner (domain-scoped write + approve)
(any authenticated user)        ──►  Requester (create/edit own drafts)
(any authenticated user)        ──►  Consumer (read-only library)
```

### Role Resolution (per request)

```python
def resolve_roles(user_claims: dict) -> list[str]:
    groups = user_claims.get("groups", [])  # Entra group IDs from JWT
    roles = ["CONSUMER"]  # Everyone gets Consumer

    if ADMIN_GROUP_ID in groups:
        roles.append("ADMIN")
    if AUDITOR_GROUP_ID in groups:
        roles.append("AUDITOR")
    for gid in groups:
        if gid in DOMAIN_OWNER_GROUPS:
            roles.append(f"DOMAIN_OWNER:{DOMAIN_OWNER_GROUPS[gid]}")

    # Always a REQUESTER (can create own drafts)
    roles.append("REQUESTER")

    # Contract-specific roles from responsibilities table
    contract_roles = query_responsibilities(groups + [user_claims["oid"]])
    roles.extend(contract_roles)

    return roles
```

---

## 8.2 Least Privilege

### Service Principals

| Principal | Purpose | Permissions |
|-----------|---------|-------------|
| `sp-contract-app` | App backend → SQL Warehouse | `USE CATALOG governance`, `SELECT/INSERT/UPDATE` on `data_contracts` schema, `ALTER` on contracted objects (for tagging) |
| `sp-ado-integration` | ADO REST API calls | ADO project-scoped PAT: Work Items (Read/Write) |
| `sp-entra-reader` | Entra Graph API | `GroupMember.Read.All`, `User.Read.All` (read-only) |
| `sp-llm-caller` | Model Serving endpoint | Token scoped to specific endpoint, no workspace admin |
| `sp-dq-runner` | DQ workflow execution | `SELECT` on all contracted objects, `INSERT` on DQ result tables |

### Unity Catalog Grants

```sql
-- App service principal
GRANT USE CATALOG ON CATALOG governance TO `sp-contract-app`;
GRANT USE SCHEMA ON SCHEMA governance.data_contracts TO `sp-contract-app`;
GRANT SELECT, MODIFY ON SCHEMA governance.data_contracts TO `sp-contract-app`;

-- For UC tagging (stamping)
GRANT ALTER ON TABLE prod_catalog.gold.* TO `sp-contract-app`;
-- (Scoped per catalog/schema as needed, not blanket)

-- DQ runner
GRANT USE CATALOG ON CATALOG prod_catalog TO `sp-dq-runner`;
GRANT SELECT ON CATALOG prod_catalog TO `sp-dq-runner`;
GRANT MODIFY ON SCHEMA governance.data_contracts TO `sp-dq-runner`;

-- Quarantine schema
GRANT ALL PRIVILEGES ON SCHEMA governance.quarantine TO `sp-dq-runner`;

-- Read-only for auditors
GRANT USE CATALOG ON CATALOG governance TO `SG-DataContracts-Auditor`;
GRANT SELECT ON SCHEMA governance.data_contracts TO `SG-DataContracts-Auditor`;
```

### Row-Level Security (Future)

For multi-tenant scenarios, implement row-level security on contracts table:
```sql
-- Users can only see contracts for their domain (Domain Owners)
-- Admins and Auditors see all
CREATE FUNCTION governance.data_contracts.contract_filter(domain STRING)
RETURN (
    IS_ACCOUNT_GROUP_MEMBER('SG-DataContracts-Admin')
    OR IS_ACCOUNT_GROUP_MEMBER('SG-DataContracts-Auditor')
    OR IS_ACCOUNT_GROUP_MEMBER(CONCAT('SG-DataContracts-DomainOwner-', domain))
);
```

---

## 8.3 Secrets Management

### Azure Key Vault Integration

| Secret | Key Vault Secret Name | Consumer |
|--------|----------------------|----------|
| ADO shared secret | `ado-webhook-shared-secret` | App API (webhook validation) |
| ADO PAT | `ado-service-principal-pat` | App API (ADO REST calls) |
| Entra SP client secret | `entra-reader-client-secret` | App API (Graph calls) |
| Teams webhook URLs | `teams-webhook-{group-id}` | Notification service |
| SQL Warehouse token | Managed identity (no secret) | App API |
| LLM endpoint token | Managed identity (no secret) | Prefill service |

### Access Pattern

```python
from azure.identity import ManagedIdentityCredential
from azure.keyvault.secrets import SecretClient

credential = ManagedIdentityCredential()
kv_client = SecretClient(
    vault_url="https://{vault-name}.vault.azure.net",
    credential=credential
)

# Secrets cached in memory with TTL (15 min)
# Never logged, never stored in Delta tables
ado_secret = kv_client.get_secret("ado-webhook-shared-secret").value
```

### Rules

- **No secrets in code, config files, or Delta tables.**
- Managed identity preferred over client secrets where possible.
- Secrets rotated every 90 days (Key Vault rotation policy).
- App logs redact any value matching secret patterns.

---

## 8.4 LLM Governance

### Data Minimization / Redaction

Before sending context to the LLM:

```python
def prepare_llm_input(work_item: dict, schema_info: dict) -> str:
    """Redact PII and sensitive data before LLM call."""

    # 1. Redact PII from work item text
    redacted_text = redact_pii(work_item["description"])
    # Patterns: emails → <EMAIL>, phone → <PHONE>, names → <PERSON>,
    # connection strings → <CONN_STRING>, keys → <API_KEY>

    # 2. Strip column sample data (only send metadata)
    safe_schema = [{
        "column_name": c["column_name"],
        "data_type": c["data_type"],
        "is_nullable": c["is_nullable"]
        # NO sample values, NO actual data
    } for c in schema_info["columns"]]

    # 3. Limit input size
    truncated_text = redacted_text[:4000]  # Max input context

    return build_prompt(truncated_text, safe_schema)
```

### Prompt Registry

All LLM prompts are:
1. **Registered** in `llm_prompt_registry` before use.
2. **Versioned** (prompt_id + version).
3. **Approved** by a governance admin before activation.
4. **Immutable** once approved (new version required for changes).

### LLM Call Logging

Every invocation is logged in `llm_call_log`:
- Input/output hashes (NOT raw content — that's in restricted table).
- Token counts, latency, status.
- Caller UPN and IP.
- Linked draft_id for traceability.

### Raw Payload Storage

```sql
-- Restricted table: column-level ACLs
CREATE TABLE governance.data_contracts.llm_raw_payloads (
    call_id         STRING,     -- FK → llm_call_log
    redacted_input  STRING,     -- The prompt after redaction
    raw_output      STRING,     -- LLM response
    created_at      TIMESTAMP
);

-- Only governance admins can read
GRANT SELECT ON TABLE governance.data_contracts.llm_raw_payloads
TO `SG-DataContracts-Admin`;
-- Explicitly deny to all others (default)
```

### Model Version Tracking

| Field | Tracked In |
|-------|-----------|
| Model ID (e.g., `dbrx-instruct`) | `llm_prompt_registry.model_id` |
| Model version | `llm_prompt_registry.model_version` |
| Endpoint name | `llm_call_log` (derived from prompt_id) |
| Token usage | `llm_call_log.input_tokens`, `output_tokens` |

---

## 8.5 End-to-End Audit Traceability

### Full Chain

```
work_item_id (ADO)
  └─► draft_id (draft_sessions)
        └─► contract_id (contracts)
              ├─► version_id (contract_versions)
              ├─► llm_call_id (llm_call_log, via draft_id)
              ├─► dq_run_id (dq_rule_runs)
              │     └─► result_id (dq_results)
              │           └─► incident_id (dq_incidents)
              │                 └─► breach_id (dq_sla_breaches)
              └─► stamp audit entries (audit_log)
```

### Correlation ID

Every API request generates a `correlation_id` (UUID) that is:
- Passed to all downstream operations (DB writes, API calls, notifications).
- Stored in `audit_log.correlation_id`.
- Included in ADO comments for cross-system traceability.
- Logged in application logs for debugging.

### Audit Query Examples

```sql
-- Full lifecycle for a work item
SELECT * FROM governance.data_contracts.audit_log
WHERE work_item_id = '12345'
ORDER BY timestamp;

-- All actions for a contract
SELECT * FROM governance.data_contracts.audit_log
WHERE entity_type = 'CONTRACT' AND entity_id = 'dc-xxx'
ORDER BY timestamp;

-- Cross-reference: from incident back to work item
SELECT
    i.incident_id,
    i.asset_fqn,
    c.contract_id,
    c.contract_name,
    wl.work_item_id,
    wl.work_item_url
FROM governance.data_contracts.dq_incidents i
JOIN governance.data_contracts.contracts c ON i.contract_id = c.contract_id
JOIN governance.data_contracts.work_item_links wl ON c.contract_id = wl.contract_id
WHERE i.incident_id = 'inc-xxx';
```

### Retention & Archival

| Table | Retention | Archive |
|-------|-----------|---------|
| `audit_log` | 7 years | Cold storage after 1 year |
| `llm_call_log` | 2 years | Purge after retention |
| `llm_raw_payloads` | 90 days | Purge (data minimization) |
| `dq_results` | 2 years | Cold storage after 6 months |
| `dq_incidents` | 3 years | Cold storage after 1 year |
| `contract_versions` | Indefinite | Part of contract history |

Implemented via Delta table properties:
```sql
ALTER TABLE governance.data_contracts.audit_log
SET TBLPROPERTIES ('delta.logRetentionDuration' = 'interval 2555 days');
```

---

## 8.6 Network Security

| Connection | Security |
|-----------|----------|
| ADO → App API | HTTPS + shared secret + IP allowlist (ADO service IPs) |
| App API → SQL Warehouse | Private endpoint (workspace internal) |
| App API → Key Vault | Private endpoint + managed identity |
| App API → ADO REST | HTTPS + OAuth bearer token |
| App API → Entra Graph | HTTPS + OAuth bearer token |
| App API → LLM Endpoint | Workspace internal (Model Serving) |
| App API → Teams | HTTPS via Logic App (outbound only) |

### Databricks App Networking

- Databricks Apps run within the workspace VNet.
- No public endpoints exposed (access via workspace URL).
- All external API calls (ADO, Entra, Teams) go through workspace egress.

---

## 8.7 Data Classification

All `schema_expectations` include a `classification` field:

| Classification | Handling |
|---------------|----------|
| `PUBLIC` | No restrictions |
| `INTERNAL` | Workspace access only |
| `SENSITIVE` | Column-level ACLs, audit access |
| `PII` | Redacted in LLM inputs, masked in DQ failure samples, subject to GDPR/DPA |
| `RESTRICTED` | Not included in any LLM context, minimal logging |

The DQ engine respects classification when building failure detail samples:
```python
def sample_failures(rows, limit=5, redact_pii=True):
    """Return sample of failing rows with PII redacted."""
    sample = rows[:limit]
    if redact_pii:
        for row in sample:
            for col, classification in get_column_classifications(row):
                if classification in ('PII', 'RESTRICTED'):
                    row[col] = '***REDACTED***'
    return sample
```
