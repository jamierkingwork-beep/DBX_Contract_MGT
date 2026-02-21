# 5. Automation Flows

## 5.1 Sequence Flow A: ADO-Triggered Draft → Approval → Activation

### Preconditions
- ADO work item has custom field "Data Contract Required" = TRUE
- ADO service hook configured to fire on work item state change to "Change Approval"
- Databricks App API reachable from ADO (via Azure networking / App proxy)

### Step-by-Step Flow

```
Step  Actor              Action
────  ─────              ──────
 1    ADO User           Sets "Data Contract Required" = TRUE on work item WI-12345.
                         Transitions work item to "Change Approval" state.

 2    ADO Service Hook   Fires HTTP POST to Databricks App:
                         POST /api/v1/drafts
                         {
                           "work_item_id": "12345",
                           "work_item_url": "https://dev.azure.com/org/proj/_workitems/edit/12345",
                           "work_item_type": "USER_STORY",
                           "ado_project": "DataPlatform",
                           "ado_area_path": "DataPlatform\\Customer\\Ingestion",
                           "requester_upn": "jane.doe@company.com"
                         }
                         Headers: X-ADO-Secret: <shared-secret-from-keyvault>

 3    App API            Validates webhook secret.
                         Creates contract (status=DRAFT_PENDING_REQUESTER).
                         Creates draft_session (prefill_status=NOT_STARTED).
                         Creates work_item_link.
                         Writes audit_log: CONTRACT CREATED.
                         Returns 201 { draft_id, contract_id }.

 4    App API (async)    Triggers LLM prefill pipeline:
                         a. Fetch ADO work item details via ADO REST API:
                            - Title, description, acceptance criteria, tags, area path
                         b. (Optional) Fetch PR diffs linked to work item
                         c. (Optional) Load dbt manifest from Volumes
                         d. Query Entra Graph API for requester's group memberships
                         e. Query UC INFORMATION_SCHEMA for any tables referenced
                         f. Build LLM prompt from registered template
                            - Redact PII from input (email → <EMAIL>, etc.)
                            - Include: work item text, tags, area path, schema metadata
                         g. Call LLM endpoint (Databricks Model Serving)
                         h. Log call in llm_call_log
                         i. Parse LLM response → suggested contract_spec fields
                         j. Store suggestions in draft_session
                         k. Update prefill_status=COMPLETED (or FAILED)

 5    App API            Sends notification to requester:
                         - Email (via Logic App) or Teams message
                         - "A data contract draft has been created for WI-12345.
                            Click here to complete it: [App URL]/contracts/{contract_id}/edit"

 6    Requester          Opens contract editor in Databricks App.
                         Sees AI-prefilled fields with "AI Suggested" badges.
                         Reviews, confirms/edits each field:
                         - Contract name, purpose, owner group
                         - Contracted objects (UC tables)
                         - Schema expectations
                         - DQ rules
                         - SLA definitions
                         - Responsibilities

 7    Requester          Confirms all AI suggestions (badges cleared).
                         Clicks "Submit for Approval".

 8    App API            Validates contract_spec:
                         - All required fields present
                         - All AI suggestions confirmed
                         - At least one contracted object
                         - SQL expressions parseable
                         Generates version snapshot (contract_versions row).
                         Status → PENDING_APPROVAL.
                         Writes audit_log: SUBMITTED_FOR_APPROVAL.

 9    App API            Identifies approvers:
                         - Domain Owner group for contract's domain
                         - Or Contract Admin group
                         Sends approval notification (Teams + email).

10    Approver           Opens /approvals page.
                         Reviews contract_spec, diff from prior version (if any).
                         Clicks "Approve" with comment.

11    App API            Status → APPROVED.
                         Sets approved_by, approved_at.
                         Writes audit_log: APPROVED.
                         Notifies requester: "Your contract has been approved."

12    Approver/Admin     Clicks "Activate" on the contract.

13    App API            Triggers UC stamping (async job):
                         For each contracted_object:
                           a. ALTER TABLE {asset_fqn} SET TAGS (
                                'data_contract_id' = '{contract_id}',
                                'owner_group_id' = '{owner_group_id}',
                                'contract_version' = '{version_number}'
                              );
                           b. COMMENT ON TABLE {asset_fqn} IS
                              'Data Contract: {contract_name} | ID: {contract_id}';
                           c. Verify tags applied (read back).
                           d. Log each stamp in audit_log.
                         Idempotency: check existing tags before SET;
                         if already set with same values, skip (no-op).

14    App API            On stamping success:
                         Status → ACTIVE.
                         Sets activated_at.
                         Writes audit_log: ACTIVATED.

15    App API            Updates ADO work item via ADO REST API:
                         PATCH /org/proj/_apis/wit/workitems/{work_item_id}
                         Adds:
                         - Custom field "Data Contract ID" = contract_id
                         - Custom field "Data Contract Status" = "ACTIVE"
                         - Hyperlink to contract in Databricks App
                         - Comment: "Data contract {contract_name} (v{version})
                           has been approved and activated."

16    ADO Pipeline       (Optional) Release gate checks:
                         GET /api/v1/contracts?work_item_id=12345&status=ACTIVE
                         If no ACTIVE contract → gate fails, blocks deployment.
```

---

## 5.2 ADO Integration Details

### Service Hook Configuration (ADO → App)

| Setting | Value |
|---------|-------|
| Trigger | Work item updated |
| Filter | State = "Change Approval" AND "Data Contract Required" = TRUE |
| Action | HTTP POST |
| URL | `https://{app-url}/api/v1/ado/callback` |
| Auth | Shared secret in header `X-ADO-Secret` |
| Content Type | application/json |

### ADO REST API Calls (App → ADO)

| Purpose | API Call |
|---------|----------|
| Fetch work item | `GET /_apis/wit/workitems/{id}?$expand=all` |
| Update work item | `PATCH /_apis/wit/workitems/{id}` |
| Fetch linked PRs | `GET /_apis/wit/workitems/{id}/relations` → PR links |
| Fetch PR diff | `GET /_apis/git/repositories/{repo}/pullrequests/{prId}/iterations` |

**Auth:** Service principal with PAT or OAuth (stored in Key Vault).

### ADO Custom Fields (to be created)

| Field | Type | Purpose |
|-------|------|---------|
| `Custom.DataContractRequired` | Boolean | Toggle to initiate contract creation |
| `Custom.DataContractId` | String | Populated by App after activation |
| `Custom.DataContractStatus` | String | Synced from App: DRAFT/PENDING/ACTIVE/etc. |

---

## 5.3 UC Stamping — Idempotent Implementation

```python
# Pseudocode for stamping a single contracted object
def stamp_uc_object(asset_fqn: str, contract_id: str,
                     owner_group_id: str, version: int):

    # 1. Read current tags
    current_tags = sql(f"""
        SELECT tag_name, tag_value
        FROM system.information_schema.table_tags
        WHERE catalog_name = '{catalog}'
          AND schema_name = '{schema}'
          AND table_name = '{table}'
          AND tag_name IN ('data_contract_id', 'owner_group_id',
                           'contract_version')
    """)

    desired = {
        'data_contract_id': contract_id,
        'owner_group_id': owner_group_id,
        'contract_version': str(version)
    }

    # 2. Compare — only stamp if different
    if current_tags_match(current_tags, desired):
        log_audit("STAMP_SKIPPED", "Tags already match")
        return "NO_CHANGE"

    # 3. Apply tags
    sql(f"""
        ALTER TABLE {asset_fqn} SET TAGS (
            'data_contract_id' = '{contract_id}',
            'owner_group_id' = '{owner_group_id}',
            'contract_version' = '{version}'
        )
    """)

    # 4. Apply comment
    sql(f"""
        COMMENT ON TABLE {asset_fqn} IS
        'Data Contract: {contract_id} | Owner: {owner_group_id} | Version: {version}'
    """)

    # 5. Verify
    verify = sql(f"DESCRIBE TABLE EXTENDED {asset_fqn}")
    assert 'data_contract_id' in verify.tags

    # 6. Audit
    log_audit("STAMP_APPLIED", asset_fqn, contract_id)
    return "STAMPED"
```

### Rollback on Partial Failure

If stamping fails midway through multiple objects:
1. Log which objects were stamped and which failed.
2. Contract status remains `APPROVED` (not moved to `ACTIVE`).
3. Retry button shown in UI for failed stamps.
4. Audit log captures the partial state.
5. No automatic un-stamping of successfully stamped objects (stamps are additive).

---

## 5.4 Release Gate Integration (Optional)

ADO release pipelines can call the contract API as a gate:

```yaml
# azure-pipelines.yml (gate snippet)
- task: InvokeRestAPI@1
  displayName: 'Check Data Contract Status'
  inputs:
    connectionType: 'connectedServiceName'
    serviceConnection: 'DatabricksContractAPI'
    method: 'GET'
    urlSuffix: '/api/v1/contracts?work_item_id=$(System.WorkItemId)&status=ACTIVE'
    successCriteria: 'eq(root[''data''].length, 1)'
    waitForCompletion: 'true'
```

If no ACTIVE contract exists for the work item, the gate fails and the release is blocked until the contract is completed.

---

## 5.5 Notification Templates

### Draft Created (to Requester)
```
Subject: Action Required — Data Contract Draft Created for WI-{work_item_id}

A data contract draft has been created for your work item:
- Work Item: {work_item_title} (WI-{work_item_id})
- Domain: {suggested_domain}
- AI prefill: {prefill_status}

Complete your contract: {app_url}/contracts/{contract_id}/edit

This contract must be active before your change can progress to release.
```

### Pending Approval (to Approvers)
```
Subject: Approval Required — Data Contract: {contract_name}

A data contract is awaiting your approval:
- Contract: {contract_name}
- Domain: {domain} / {data_product}
- Submitted by: {requester}
- Objects: {object_count} tables/views

Review and approve: {app_url}/approvals
```

### Activated (to Requester + ADO comment)
```
Subject: Data Contract Activated — {contract_name}

Your data contract has been approved and activated:
- Contract ID: {contract_id}
- Version: {version_number}
- Contracted Objects: {object_list}
- UC tags applied: ✓

Your ADO work item WI-{work_item_id} has been updated.
```
