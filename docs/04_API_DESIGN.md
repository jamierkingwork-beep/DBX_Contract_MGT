# 4. Backend / API Design

## 4.1 Framework & Hosting

- **Framework:** FastAPI (Python 3.11+)
- **Hosting:** Databricks Apps (container-based, workspace-integrated)
- **Auth:** Databricks OIDC token → Entra ID claims → role resolution
- **Database:** `databricks-sql-connector` → SQL Warehouse → Delta tables in UC
- **Idempotency:** Client-generated `Idempotency-Key` header (UUID); server deduplicates within 24h window via `idempotency_keys` table

---

## 4.2 Common Patterns

### Request/Response Envelope

```json
// Success
{
  "status": "ok",
  "data": { ... },
  "meta": { "request_id": "uuid", "timestamp": "ISO8601" }
}

// Error
{
  "status": "error",
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Contract name is required",
    "details": [ { "field": "contract_name", "issue": "required" } ]
  },
  "meta": { "request_id": "uuid", "timestamp": "ISO8601" }
}
```

### Error Codes

| HTTP | Code | Meaning |
|------|------|---------|
| 400 | `VALIDATION_ERROR` | Invalid input |
| 401 | `UNAUTHORIZED` | Missing/invalid token |
| 403 | `FORBIDDEN` | Insufficient role |
| 404 | `NOT_FOUND` | Resource doesn't exist |
| 409 | `CONFLICT` | Duplicate / status conflict |
| 422 | `IDEMPOTENCY_CONFLICT` | Same idempotency key, different payload |
| 500 | `INTERNAL_ERROR` | Server error |
| 503 | `WAREHOUSE_UNAVAILABLE` | SQL Warehouse not running |

---

## 4.3 Endpoints

### 4.3.1 Contracts

#### `POST /api/v1/contracts`
Create a new contract (and initial version).

**Request body:**
```json
{
  "contract_name": "Customer 360 Gold Contract",
  "domain": "Customer",
  "data_product": "Customer 360",
  "purpose": "Schema and quality guarantees for customer gold table",
  "owner_group_id": "entra-group-uuid",
  "work_item_id": "12345",
  "work_item_url": "https://dev.azure.com/..."
}
```

**Response:** `201 Created` → contract object with `contract_id`, `version_id`, status=`DRAFT_PENDING_REQUESTER`.

**Idempotency:** `Idempotency-Key` header. If same key seen, return original response.

---

#### `GET /api/v1/contracts`
List/search contracts.

**Query params:**
- `domain` — filter by domain
- `data_product` — filter by data product
- `owner_group_id` — filter by owner group
- `status` — filter by status (comma-separated for multiple)
- `asset_fqn` — search contracted objects by FQN (partial match)
- `requester` — filter by created_by UPN
- `q` — full-text search across name, purpose, domain
- `page`, `page_size` — pagination (default 20, max 100)
- `sort_by`, `sort_order` — sorting

**Response:** `200 OK` → paginated list of contract summaries.

---

#### `GET /api/v1/contracts/{contract_id}`
Get full contract detail including current version spec.

**Response:** `200 OK` → contract + embedded current_version + contracted_objects + rules + SLAs.

---

#### `PATCH /api/v1/contracts/{contract_id}`
Update contract metadata (name, domain, purpose, owner_group).

**Allowed statuses:** `DRAFT_PENDING_REQUESTER` only.
**Response:** `200 OK` → updated contract.

---

#### `POST /api/v1/contracts/{contract_id}/submit`
Submit draft for approval.

**Preconditions:**
- Status must be `DRAFT_PENDING_REQUESTER`
- All AI-suggested fields must be confirmed
- At least one contracted object
- Validation rules pass

**Side effects:**
- Status → `PENDING_APPROVAL`
- Audit log entry
- Notification sent to approvers

**Response:** `200 OK` → updated contract with `PENDING_APPROVAL` status.

---

#### `POST /api/v1/contracts/{contract_id}/approve`
Approve a contract.

**Access:** Approver role only.
**Precondition:** Status must be `PENDING_APPROVAL`.

**Request body:**
```json
{
  "comment": "Approved — schema and rules look good."
}
```

**Side effects:**
- Status → `APPROVED`
- `approved_by`, `approved_at` set
- Audit log entry

**Response:** `200 OK`.

---

#### `POST /api/v1/contracts/{contract_id}/reject`
Reject a contract.

**Request body:**
```json
{
  "reason": "Missing DQ rule for email uniqueness."
}
```

**Side effects:**
- Status → `REJECTED`
- Audit log entry
- Notification to requester

---

#### `POST /api/v1/contracts/{contract_id}/activate`
Activate an approved contract — triggers UC stamping.

**Precondition:** Status must be `APPROVED`.

**Side effects:**
- UC stamping job triggered (async)
- Status → `ACTIVE` on successful stamping
- ADO work item updated with contract link + status
- Audit log entries

**Response:** `202 Accepted` → `{ "stamping_job_id": "uuid" }`.

---

#### `POST /api/v1/contracts/{contract_id}/deprecate`
Deprecate an active contract.

**Request body:**
```json
{
  "reason": "Superseded by contract dc-xxx",
  "successor_contract_id": "dc-xxx"
}
```

---

#### `POST /api/v1/contracts/{contract_id}/new-version`
Create a new version of an existing contract (copies current spec as starting point).

**Side effects:**
- New `contract_version` row, version_number incremented
- Contract status → `DRAFT_PENDING_REQUESTER`
- Previous version preserved in history

---

### 4.3.2 Contracted Objects

#### `POST /api/v1/contracts/{contract_id}/objects`
Add a contracted object.

```json
{
  "asset_fqn": "prod_catalog.gold.customer_360",
  "asset_type": "TABLE",
  "medallion_layer": "GOLD",
  "description": "Unified customer dimension table"
}
```

#### `DELETE /api/v1/contracts/{contract_id}/objects/{object_id}`
Remove a contracted object (DRAFT status only).

---

### 4.3.3 Schema Expectations

#### `POST /api/v1/contracts/{contract_id}/objects/{object_id}/schema`
Bulk set/replace schema expectations for an object.

```json
{
  "columns": [
    {
      "column_name": "customer_id",
      "data_type": "BIGINT",
      "is_nullable": false,
      "is_primary_key": true,
      "classification": "PUBLIC",
      "ai_suggested": false
    }
  ]
}
```

#### `GET /api/v1/contracts/{contract_id}/objects/{object_id}/schema`
Get schema expectations.

#### `POST /api/v1/contracts/{contract_id}/objects/{object_id}/schema/scan`
Scan UC INFORMATION_SCHEMA and return current actual schema (for comparison/prefill).

---

### 4.3.4 Quality Rules

#### `POST /api/v1/contracts/{contract_id}/rules`
Add a DQ rule.

#### `PATCH /api/v1/contracts/{contract_id}/rules/{rule_id}`
Update a rule (expression, severity, threshold, enabled flag).

#### `DELETE /api/v1/contracts/{contract_id}/rules/{rule_id}`
Delete a rule (DRAFT status only).

#### `PATCH /api/v1/contracts/{contract_id}/rules/{rule_id}/toggle`
Enable/disable a rule (any status — operational toggle, audit-logged).

---

### 4.3.5 Drafts & Prefill

#### `POST /api/v1/drafts`
Create a draft session (ADO webhook entry point).

```json
{
  "work_item_id": "12345",
  "work_item_url": "https://dev.azure.com/...",
  "work_item_type": "USER_STORY",
  "ado_project": "DataPlatform",
  "ado_area_path": "DataPlatform\\Customer\\Ingestion",
  "requester_upn": "jane.doe@company.com"
}
```

**Side effects:**
- Creates contract in `DRAFT_PENDING_REQUESTER`
- Creates `draft_session`
- Creates `work_item_link`
- Triggers async LLM prefill
- Sends invitation notification to requester

**Response:** `201 Created` → draft session with `draft_id`, `contract_id`, prefill_status=`IN_PROGRESS`.

---

#### `GET /api/v1/drafts/{draft_id}/prefill-status`
Poll prefill progress (for UI loading state).

**Response:**
```json
{
  "prefill_status": "COMPLETED",
  "prefill_response_id": "llm-call-uuid",
  "suggestions": {
    "contract_name": { "value": "...", "confidence": 0.88 },
    "purpose": { "value": "...", "confidence": 0.75 },
    "suggested_objects": [ ... ],
    "suggested_rules": [ ... ]
  }
}
```

---

### 4.3.6 DQ Execution

#### `POST /api/v1/contracts/{contract_id}/dq/run`
Trigger an ad-hoc DQ run for a contract.

**Response:** `202 Accepted` → `{ "run_id": "uuid" }`.

#### `GET /api/v1/contracts/{contract_id}/dq/runs`
List DQ runs for a contract.

#### `GET /api/v1/dq/runs/{run_id}`
Get run detail with results.

#### `GET /api/v1/contracts/{contract_id}/dq/summary`
Aggregated DQ health: pass rate, trend, open incidents.

---

### 4.3.7 Incidents

#### `GET /api/v1/incidents`
List incidents (filterable by contract, severity, status, owner_group).

#### `GET /api/v1/incidents/{incident_id}`
Incident detail.

#### `PATCH /api/v1/incidents/{incident_id}`
Update incident (acknowledge, resolve, mark false positive).

```json
{
  "status": "RESOLVED",
  "resolution_notes": "Data source issue fixed upstream.",
  "root_cause": "UPSTREAM_DATA_ERROR"
}
```

---

### 4.3.8 UC Asset Lookup

#### `GET /api/v1/uc/catalogs`
List available UC catalogs.

#### `GET /api/v1/uc/schemas?catalog={catalog}`
List schemas in a catalog.

#### `GET /api/v1/uc/tables?catalog={catalog}&schema={schema}&q={search}`
Search tables/views (autocomplete).

#### `GET /api/v1/uc/columns?asset_fqn={fqn}`
Get column metadata from INFORMATION_SCHEMA.

---

### 4.3.9 ADO Callback

#### `POST /api/v1/ado/callback`
Internal endpoint for ADO service hook (webhook).

**Webhook payload validation:**
- Verify shared secret (stored in Key Vault)
- Validate work item fields
- Deduplicate by `work_item_id`

---

### 4.3.10 Admin

#### `GET /api/v1/admin/audit-log`
Search audit log (Admin/Auditor only).

#### `GET /api/v1/admin/llm/calls`
Search LLM call log (Admin/Auditor only).

#### `CRUD /api/v1/admin/prompts`
Manage prompt registry (Admin only).

---

## 4.4 Idempotency Implementation

```
Client sends: POST /api/v1/contracts
Headers: Idempotency-Key: <client-uuid>

Server:
1. Check `idempotency_keys` table for this key
2. If found AND payload hash matches → return stored response (200)
3. If found AND payload hash differs → return 422 IDEMPOTENCY_CONFLICT
4. If not found → process request, store key + payload hash + response, return 201
5. Keys expire after 24 hours (background cleanup)
```

---

## 4.5 Rate Limiting

| Endpoint Group | Limit | Window |
|---------------|-------|--------|
| LLM prefill | 10 req/min per user | Sliding |
| DQ trigger | 5 req/min per contract | Sliding |
| Standard API | 100 req/min per user | Sliding |
| ADO webhook | 50 req/min global | Sliding |

Implemented via in-memory sliding window (single-instance Databricks App)
with fallback to Delta-based counter for persistence across restarts.
