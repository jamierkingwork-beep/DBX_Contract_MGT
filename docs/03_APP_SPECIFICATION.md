# 3. Databricks App (UI/UX) Specification

## 3.1 Technology Stack

| Layer | Technology | Rationale |
|-------|-----------|-----------|
| Hosting | Databricks Apps | Native workspace hosting, SSO inherited |
| Backend | Python FastAPI | Async, OpenAPI auto-docs, Databricks SDK compatible |
| Frontend | Jinja2 templates + HTMX + Tailwind CSS | SSR (secure), minimal JS, fast iteration |
| Auth | Entra ID via Databricks OIDC | Workspace SSO passthrough |
| DB access | `databricks-sql-connector` | SQL Warehouse queries |

---

## 3.2 Roles & Permissions

| Role | Source | Capabilities |
|------|--------|-------------|
| **Contract Admin** | Entra group: `SG-DataContracts-Admin` | Full CRUD, approve/reject, deprecate, manage prompt registry, view audit log |
| **Domain Owner** | Entra group: `SG-DataContracts-DomainOwner-{domain}` | Create/edit contracts within domain, approve within domain |
| **Contract Requester** | Any authenticated user | Create drafts, edit own drafts, submit for approval |
| **Contract Consumer** | Any authenticated user | Read-only access to contract library, view DQ dashboards |
| **Governance Auditor** | Entra group: `SG-DataContracts-Auditor` | Read-only on all data including audit log and LLM call log |

Role resolution order:
1. Check Entra group membership via Databricks SCIM groups
2. Check `responsibilities` table for contract-specific roles
3. Fall back to authenticated user (Consumer role)

---

## 3.3 Pages & Workflows

### Page 1: **Dashboard / Home**

- **URL:** `/`
- **Access:** All authenticated users
- **Content:**
  - My Contracts: cards for contracts where user's groups are owner/steward
  - Pending Actions: drafts awaiting completion, contracts pending approval
  - Recent DQ Incidents: open incidents for user's owned contracts
  - Quick Stats: total active contracts, DQ pass rate (7-day), open incidents
  - Onboarding Banner: for new group members — "You've joined {group}. Here are your contracts and pending items."

### Page 2: **Contract Library**

- **URL:** `/contracts`
- **Access:** All authenticated users (read); Domain Owners+ (write)
- **Content:**
  - Searchable/filterable table of all contracts
  - Filters: domain, data_product, owner_group, status, requester, asset_fqn (search)
  - Columns: contract_name, domain, data_product, owner_group, status, version, last_updated
  - Click → Contract Detail page
  - "New Contract" button (for Requester+ roles)

### Page 3: **Contract Detail**

- **URL:** `/contracts/{contract_id}`
- **Access:** All authenticated (read); Owner/Steward (edit)
- **Tabs:**
  - **Overview:** name, domain, product, purpose, status badge, ownership, ADO link(s)
  - **Contracted Objects:** table of assets with medallion layer badges
  - **Schema:** column-level expectations with classification tags and AI badges
  - **Quality Rules:** rule list with severity, threshold, enabled toggle, last run status
  - **SLA:** freshness/availability targets with current compliance indicator
  - **Responsibilities:** role assignments (groups and individuals)
  - **Versions:** version history with diff viewer (side-by-side JSON diff)
  - **DQ Results:** latest run results, trend chart (7/30 day), link to incidents
  - **Audit Trail:** filtered audit_log for this contract

- **Actions (conditional on role + status):**
  - Edit → opens Contract Editor
  - Submit for Approval → status → `PENDING_APPROVAL`
  - Approve / Reject → (Approver only)
  - Activate → triggers UC stamping
  - Deprecate → sets `DEPRECATED` with reason
  - New Version → creates new version, copies spec, status → `DRAFT_PENDING_REQUESTER`

### Page 4: **Contract Editor / Wizard**

- **URL:** `/contracts/{contract_id}/edit` or `/contracts/new`
- **Access:** Requester+ (new), Owner/Steward (edit)
- **Step-by-step wizard:**

  **Step 1 — Basics**
  - Contract name, domain (dropdown), data product, purpose (textarea)
  - ADO work item link (auto-populated if ADO-initiated)
  - Owner group (Entra group picker with autocomplete)
  - All fields show AI badge if LLM-prefilled

  **Step 2 — Contracted Objects**
  - UC asset picker: catalog → schema → table/view (autocomplete against INFORMATION_SCHEMA)
  - Medallion layer selector
  - Add multiple objects
  - "Scan from dbt manifest" button (optional)

  **Step 3 — Schema Expectations**
  - Auto-populated from UC INFORMATION_SCHEMA for selected objects
  - User confirms/edits data types, nullability, PK, classification
  - AI-suggested columns highlighted with badge + confidence

  **Step 4 — Quality Rules**
  - Pre-populated rules: NOT_NULL for non-nullable columns, UNIQUE for PKs
  - Add custom rules (SQL expression builder with syntax highlighting)
  - Set severity, threshold, blocking flag
  - AI-suggested rules with badge

  **Step 5 — SLA & Freshness**
  - Add SLA definitions per object or contract-wide
  - Freshness: select timestamp column, set max staleness
  - Availability, response time targets

  **Step 6 — Responsibilities**
  - Owner group (from Step 1, read-only)
  - Add steward, consumer, approver, support roles
  - Group picker + individual picker

  **Step 7 — Review & Submit**
  - Full read-only preview of contract_spec JSON
  - "AI Suggested" fields highlighted — user must confirm or edit each
  - Validation summary (errors block submit; warnings shown)
  - "Save Draft" — persists but doesn't submit
  - "Submit for Approval" — status → `PENDING_APPROVAL`, notifies approvers

- **Validations:**
  - Contract name: required, 5-200 chars, unique within domain
  - At least one contracted object required
  - At least one quality rule required for GOLD layer objects
  - Owner group must be a valid Entra group
  - All AI-suggested fields must be confirmed before submit
  - Rule expressions must parse as valid SQL

### Page 5: **Approval Queue**

- **URL:** `/approvals`
- **Access:** Approver role (Admin or Domain Owner)
- **Content:**
  - List of contracts in `PENDING_APPROVAL` status
  - Quick view: contract name, requester, domain, submitted_at
  - Inline expand: contract_spec preview, diff from previous version
  - Actions: Approve (with comment), Reject (with reason), Request Changes (back to DRAFT)

### Page 6: **DQ Dashboard**

- **URL:** `/dq`
- **Access:** All authenticated
- **Content:**
  - Contract-level DQ health cards (pass/warn/fail)
  - Filter by domain, owner_group, severity
  - Drill-down: contract → run history → individual results
  - Incident list with status (OPEN, ACKNOWLEDGED, RESOLVED)
  - SLA breach alerts with escalation tier

### Page 7: **Incident Detail**

- **URL:** `/incidents/{incident_id}`
- **Access:** Owner group + Governance
- **Content:**
  - Incident metadata, linked rule, contract, asset
  - Timeline: created → notified → acknowledged → resolved
  - SLA breach indicator with countdown
  - Resolution form: status change, notes, root cause category
  - Link to DQ results detail

### Page 8: **Admin / Governance**

- **URL:** `/admin`
- **Access:** Contract Admin only
- **Sections:**
  - Prompt Registry: manage LLM prompt templates
  - LLM Call Log: browse/search invocations (redacted)
  - Audit Log: full searchable audit trail
  - System Health: API latency, DQ run stats, ADO sync status
  - Domain Management: manage domain list, assign domain owners

### Page 9: **Onboarding View**

- **URL:** `/onboarding`
- **Access:** All authenticated
- **Content:**
  - Auto-detects user's Entra groups
  - Shows: "Welcome to {group_name}. Your team owns X contracts."
  - Lists: active contracts, pending drafts, open incidents, upcoming SLA deadlines
  - Quick links to each contract detail

---

## 3.4 UI Flow — Contract Creation (Happy Path)

```
User/ADO ──► Landing Page ──► "New Contract" (or ADO webhook)
  │
  ├─► Wizard Step 1 (Basics) ──► LLM prefill runs in background
  │     └─► Fields appear with AI badges as prefill completes
  │
  ├─► Step 2 (Objects) ──► UC INFORMATION_SCHEMA autocomplete
  │
  ├─► Step 3 (Schema) ──► Auto-populated + AI suggestions
  │
  ├─► Step 4 (DQ Rules) ──► Template rules + AI suggestions
  │
  ├─► Step 5 (SLA) ──► Defaults + customization
  │
  ├─► Step 6 (Responsibilities) ──► Group picker
  │
  └─► Step 7 (Review) ──► Confirm AI fields ──► Submit
        │
        ├─► [Save Draft] ──► status = DRAFT_PENDING_REQUESTER
        │
        └─► [Submit] ──► status = PENDING_APPROVAL
              │
              ├─► Approver notification (email/Teams)
              │
              └─► Approval Queue ──► Approve ──► APPROVED
                    │
                    └─► Activate ──► UC Stamping ──► ACTIVE
                          │
                          └─► ADO work item updated with contract link
```

---

## 3.5 Responsive Design & Accessibility

- Target: desktop-first (Databricks workspace context), responsive down to tablet
- WCAG 2.1 AA compliance for all interactive elements
- Keyboard-navigable wizard with visible focus states
- Color-blind safe status badges (use shape + color)
- Screen reader labels on all interactive elements
