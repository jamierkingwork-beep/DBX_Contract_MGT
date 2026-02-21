# 9. Phased Implementation Plan & Testing Strategy

## 9.1 Phase Overview

```
Phase 0 ─── Foundation (Infra + Data Model)
Phase 1 ─── Core Contract CRUD + Library
Phase 2 ─── ADO Integration + LLM Prefill
Phase 3 ─── DQ Enforcement + Incident Routing
Phase 4 ─── UC Stamping + Release Gating
Phase 5 ─── Dashboards, Onboarding, Hardening
```

Each phase is a **thin vertical slice** — deployable and usable at the end of each phase.

---

## 9.2 Phase 0: Foundation

### Deliverables
- [ ] Unity Catalog schema: `governance.data_contracts`
- [ ] All Delta tables created (DDL scripts)
- [ ] Databricks App skeleton (FastAPI + health endpoint)
- [ ] Entra SSO wired to App (OIDC token validation)
- [ ] Service principals provisioned (sp-contract-app, sp-dq-runner)
- [ ] Key Vault provisioned with placeholder secrets
- [ ] CI/CD pipeline (Azure DevOps → Databricks Asset Bundles)
- [ ] Pytest infrastructure with fixtures for SQL Warehouse mocking

### What You Can Do After Phase 0
- App responds to health checks with valid auth
- Tables exist and are queryable
- CI pipeline runs tests on PR

### Key Files

```
schemas/
  ddl/
    001_create_schema.sql
    002_create_contracts.sql
    003_create_contract_versions.sql
    004_create_contracted_objects.sql
    005_create_schema_expectations.sql
    006_create_dq_rules.sql
    007_create_sla_definitions.sql
    008_create_responsibilities.sql
    009_create_work_item_links.sql
    010_create_draft_sessions.sql
    011_create_audit_log.sql
    012_create_dq_rule_runs.sql
    013_create_dq_results.sql
    014_create_dq_incidents.sql
    015_create_dq_sla_breaches.sql
    016_create_llm_prompt_registry.sql
    017_create_llm_call_log.sql
    018_create_notification_config.sql

app/
  main.py                    # FastAPI entry point
  config.py                  # Environment config
  auth/
    middleware.py             # OIDC token validation
    roles.py                 # Role resolution
  api/
    health.py                # GET /health
```

---

## 9.3 Phase 1: Core Contract CRUD + Library

### Deliverables
- [ ] Contract CRUD endpoints (POST/GET/PATCH contracts)
- [ ] Contract version creation
- [ ] Contracted objects management
- [ ] Schema expectations management
- [ ] DQ rule management (CRUD, no execution yet)
- [ ] SLA definition management
- [ ] Responsibilities management
- [ ] Contract Library page (search, filter, paginate)
- [ ] Contract Detail page (all tabs, read-only DQ tab)
- [ ] Contract Editor / Wizard (all 7 steps)
- [ ] Submit for Approval endpoint
- [ ] Approval Queue page + Approve/Reject endpoints
- [ ] Status lifecycle enforcement
- [ ] Audit log writes for all mutations
- [ ] Idempotency key middleware

### What You Can Do After Phase 1
- Manually create contracts through the UI
- Browse and search the contract library
- Submit contracts for approval, approve/reject
- Full audit trail of contract changes

### Key Files

```
app/
  api/
    contracts.py             # Contract CRUD
    objects.py               # Contracted objects
    schema.py                # Schema expectations
    rules.py                 # DQ rules CRUD
    sla.py                   # SLA definitions
    responsibilities.py      # Role assignments
    approvals.py             # Approval workflow
  services/
    contract_service.py      # Business logic
    version_service.py       # Versioning logic
    audit_service.py         # Audit log writes
    validation_service.py    # Contract spec validation
  models/
    contract.py              # Pydantic models
    common.py                # Shared types
  ui/
    templates/
      layout.html            # Base template
      dashboard.html         # Home page
      library.html           # Contract library
      detail.html            # Contract detail
      editor/
        step1_basics.html
        step2_objects.html
        step3_schema.html
        step4_rules.html
        step5_sla.html
        step6_responsibilities.html
        step7_review.html
      approvals.html         # Approval queue
    static/
      css/
      js/
```

---

## 9.4 Phase 2: ADO Integration + LLM Prefill

### Deliverables
- [ ] ADO webhook receiver endpoint (`POST /api/v1/ado/callback`)
- [ ] Webhook secret validation
- [ ] Draft session creation from ADO trigger
- [ ] ADO REST API client (fetch work item details, update work item)
- [ ] Entra Graph API client (group membership lookup)
- [ ] LLM prompt registry (admin CRUD)
- [ ] LLM prefill pipeline (async):
  - Fetch ADO context
  - Fetch UC INFORMATION_SCHEMA
  - Build redacted prompt
  - Call Model Serving
  - Parse suggestions
  - Log call
- [ ] Prefill status polling endpoint
- [ ] AI-suggested badges in UI (visual indicator + confirm/edit)
- [ ] Notification service (email/Teams invitation to requester)
- [ ] ADO work item update on contract activation
- [ ] Draft sessions tracking in DB

### What You Can Do After Phase 2
- ADO toggle triggers contract draft creation
- LLM prefills contract fields (human must confirm)
- Requester receives notification with link to complete draft
- ADO work item updated with contract status

### Key Files

```
app/
  api/
    drafts.py                # Draft endpoints
    ado_callback.py          # ADO webhook receiver
    admin/
      prompts.py             # Prompt registry CRUD
  services/
    ado_client.py            # ADO REST API wrapper
    entra_client.py          # Entra Graph API wrapper
    llm_service.py           # LLM call orchestration
    prefill_service.py       # Prefill pipeline
    redaction_service.py     # PII redaction
    notification_service.py  # Teams/email notifications
  config/
    prompt_templates/
      contract_prefill_v1.txt  # Default prompt template

automation/
  ado/
    service_hook_config.json   # ADO service hook setup guide
    custom_fields.json         # ADO custom field definitions
```

---

## 9.5 Phase 3: DQ Enforcement + Incident Routing

### Deliverables
- [ ] DQ execution engine (rule runner)
- [ ] Scheduled DQ workflow (Databricks Workflow / job)
- [ ] DQ result storage (dq_rule_runs, dq_results)
- [ ] Incident creation on rule failure
- [ ] Incident deduplication logic
- [ ] Teams notification on incident (Adaptive Card)
- [ ] SLA escalation checker (scheduled)
- [ ] SLA breach creation + tier 2/3 escalation
- [ ] Incident management endpoints (acknowledge, resolve)
- [ ] Incident detail page
- [ ] DQ Dashboard page (contract health, trends)
- [ ] Optional quarantine handling
- [ ] PII redaction in failure samples
- [ ] notification_config table management

### What You Can Do After Phase 3
- DQ rules execute on schedule against contracted objects
- Failures create incidents, routed to owner group via Teams
- SLA countdown and escalation tiers work
- Team can acknowledge and resolve incidents in the app
- DQ dashboard shows contract health

### Key Files

```
dq_framework/
  runner.py                  # DQ execution engine
  rule_evaluator.py          # Single rule evaluation
  freshness_checker.py       # Freshness SLA checks
  quarantine_handler.py      # Quarantine logic (optional)
  scheduler_config.py        # Schedule definitions

app/
  api/
    dq.py                    # DQ run trigger, results, summary
    incidents.py             # Incident CRUD
  services/
    dq_service.py            # DQ orchestration
    incident_service.py      # Incident creation + routing
    escalation_service.py    # SLA breach + escalation
    teams_service.py         # Teams Adaptive Card posting
  ui/
    templates/
      dq_dashboard.html
      incident_detail.html

automation/
  workflows/
    dq_scheduled_job.py      # Databricks Workflow entry point
    escalation_checker.py    # Runs every 5 min
```

---

## 9.6 Phase 4: UC Stamping + Release Gating

### Deliverables
- [ ] UC stamping engine (idempotent tag/comment application)
- [ ] Activate endpoint triggers async stamping
- [ ] Stamping verification (read-back check)
- [ ] Partial failure handling + retry UI
- [ ] ADO release gate endpoint
- [ ] Release gate pipeline task (YAML template)
- [ ] Deprecation flow (remove/update UC tags)

### What You Can Do After Phase 4
- Approved contracts get tags stamped into Unity Catalog
- UC assets are discoverable by contract metadata
- ADO releases can be gated on contract status

### Key Files

```
app/
  services/
    stamping_service.py      # UC tag/comment stamping
    uc_client.py             # Unity Catalog API wrapper
  api/
    activation.py            # Activate + stamping trigger
    release_gate.py          # ADO release gate check

automation/
  ado/
    release_gate_task.yml    # Pipeline YAML for gate
```

---

## 9.7 Phase 5: Dashboards, Onboarding, Hardening

### Deliverables
- [ ] Home dashboard (my contracts, pending actions, incidents)
- [ ] Onboarding page (group-based contract discovery)
- [ ] Admin page (audit log, LLM call log, system health)
- [ ] Domain management
- [ ] Contract version diff viewer
- [ ] DQ trend charts (sparklines, 30-day)
- [ ] Performance optimization (query caching, pagination tuning)
- [ ] Rate limiting implementation
- [ ] Error handling hardening
- [ ] Accessibility audit (WCAG 2.1 AA)
- [ ] Load testing
- [ ] Security penetration testing
- [ ] Documentation (user guide, API docs, runbook)

### What You Can Do After Phase 5
- Full production-ready system
- Self-service onboarding for new team members
- Governance admins have full visibility and control
- System handles production-scale load

### Key Files

```
app/
  ui/
    templates/
      onboarding.html
      admin/
        audit_log.html
        llm_calls.html
        system_health.html
        domains.html
      components/
        version_diff.html
        sparkline_chart.html
  middleware/
    rate_limiter.py
    error_handler.py
    cache.py
```

---

## 9.8 Testing Strategy

### Testing Pyramid

```
        ╱ E2E Tests ╲          (few, slow, high confidence)
       ╱─────────────╲
      ╱ Integration    ╲       (moderate count)
     ╱──────────────────╲
    ╱   Unit Tests       ╲    (many, fast, isolated)
   ╱──────────────────────╲
```

### Unit Tests

**Scope:** Individual functions and classes, mocked dependencies.
**Framework:** `pytest` + `pytest-asyncio` (for async FastAPI handlers).
**Coverage target:** ≥80% line coverage.

| Module | Unit Test Focus |
|--------|----------------|
| `contract_service.py` | Status transitions, validation, version creation |
| `validation_service.py` | contract_spec JSON validation, required field checks |
| `redaction_service.py` | PII pattern matching, edge cases |
| `prefill_service.py` | LLM response parsing, suggestion extraction |
| `incident_service.py` | Deduplication logic, severity mapping |
| `escalation_service.py` | SLA timer calculation, tier assignment |
| `stamping_service.py` | Idempotency check, tag comparison |
| `roles.py` | Role resolution from Entra groups |
| Pydantic models | Serialization, validation, defaults |

**Example:**
```python
# tests/unit/test_contract_service.py

def test_submit_requires_confirmed_ai_fields():
    """Cannot submit if AI suggestions are unconfirmed."""
    contract = make_contract(status="DRAFT_PENDING_REQUESTER")
    schema = [make_schema_expectation(ai_suggested=True, confirmed_by=None)]

    with pytest.raises(ValidationError, match="unconfirmed AI suggestions"):
        contract_service.submit_for_approval(contract, schema)


def test_status_transition_valid():
    """DRAFT_PENDING_REQUESTER → PENDING_APPROVAL is valid."""
    assert contract_service.is_valid_transition(
        "DRAFT_PENDING_REQUESTER", "PENDING_APPROVAL"
    )


def test_status_transition_invalid():
    """Cannot go from DRAFT directly to ACTIVE."""
    assert not contract_service.is_valid_transition(
        "DRAFT_PENDING_REQUESTER", "ACTIVE"
    )
```

### Integration Tests

**Scope:** API endpoints with real (test) SQL Warehouse, mocked external services.
**Framework:** `pytest` + `httpx` (TestClient) + test Delta tables.
**Environment:** Dedicated test schema `governance.data_contracts_test`.

| Test Area | What's Tested |
|-----------|--------------|
| Contract CRUD | Full create → read → update → submit → approve → activate cycle |
| ADO webhook | Webhook reception → draft creation → prefill trigger |
| DQ execution | Rule execution against test data → result storage → incident creation |
| UC stamping | Tag application → verification → idempotency (against test tables) |
| Auth/RBAC | Role-based access control for each endpoint |
| Idempotency | Duplicate requests return same response |

**Example:**
```python
# tests/integration/test_contract_lifecycle.py

@pytest.mark.integration
async def test_full_contract_lifecycle(client, test_db):
    """Test complete contract lifecycle: create → submit → approve → activate."""

    # Create contract
    resp = await client.post("/api/v1/contracts", json={
        "contract_name": "Test Contract",
        "domain": "Test",
        "data_product": "TestProduct",
        "purpose": "Integration test",
        "owner_group_id": TEST_GROUP_ID
    })
    assert resp.status_code == 201
    contract_id = resp.json()["data"]["contract_id"]

    # Add contracted object
    resp = await client.post(f"/api/v1/contracts/{contract_id}/objects", json={
        "asset_fqn": "test_catalog.test_schema.test_table",
        "asset_type": "TABLE",
        "medallion_layer": "GOLD"
    })
    assert resp.status_code == 201

    # Add schema + confirm (no AI suggestions)
    resp = await client.post(
        f"/api/v1/contracts/{contract_id}/objects/{obj_id}/schema",
        json={"columns": [{"column_name": "id", "data_type": "BIGINT",
                           "is_nullable": False, "is_primary_key": True,
                           "ai_suggested": False}]}
    )

    # Add DQ rule
    resp = await client.post(f"/api/v1/contracts/{contract_id}/rules", json={
        "rule_name": "not_null_id",
        "rule_type": "NOT_NULL",
        "rule_expression": "SELECT * FROM {fqn} WHERE id IS NULL",
        "severity": "CRITICAL",
        "threshold_pct": 0.0,
        "is_blocking": False
    })

    # Submit
    resp = await client.post(f"/api/v1/contracts/{contract_id}/submit")
    assert resp.status_code == 200
    assert resp.json()["data"]["status"] == "PENDING_APPROVAL"

    # Approve (as admin)
    resp = await client.post(
        f"/api/v1/contracts/{contract_id}/approve",
        json={"comment": "Approved"},
        headers={"X-Test-Role": "ADMIN"}
    )
    assert resp.status_code == 200

    # Activate
    resp = await client.post(f"/api/v1/contracts/{contract_id}/activate")
    assert resp.status_code == 202

    # Verify final state
    resp = await client.get(f"/api/v1/contracts/{contract_id}")
    assert resp.json()["data"]["status"] == "ACTIVE"

    # Verify audit trail
    resp = await client.get(f"/api/v1/admin/audit-log?entity_id={contract_id}")
    actions = [e["action"] for e in resp.json()["data"]]
    assert "CREATED" in actions
    assert "SUBMITTED_FOR_APPROVAL" in actions
    assert "APPROVED" in actions
    assert "ACTIVATED" in actions
```

### E2E Tests

**Scope:** Full user journeys through the UI.
**Framework:** Playwright (Python) against deployed staging App.
**Environment:** Staging workspace with test data.

| Journey | Steps |
|---------|-------|
| ADO → Contract Activation | Simulate ADO webhook → open draft → complete wizard → submit → approve → activate → verify UC tags |
| DQ Failure → Resolution | Inject bad data → wait for DQ run → verify incident → verify Teams message → resolve in UI |
| Library Browse | Search by domain → filter by status → view detail → check all tabs |
| New Version | Open active contract → create new version → edit → submit → approve |

**Example:**
```python
# tests/e2e/test_contract_creation_journey.py

@pytest.mark.e2e
async def test_create_contract_via_wizard(page: Page):
    """Full wizard journey via browser."""
    await page.goto(f"{APP_URL}/contracts/new")

    # Step 1: Basics
    await page.fill("#contract_name", "E2E Test Contract")
    await page.select_option("#domain", "Customer")
    await page.fill("#data_product", "E2E Product")
    await page.fill("#purpose", "End-to-end test contract")
    await page.click("#next-step")

    # Step 2: Objects
    await page.fill("#asset_search", "test_catalog.gold.test_table")
    await page.click(".asset-result:first-child")
    await page.click("#next-step")

    # ... (steps 3-6)

    # Step 7: Review & Submit
    await page.click("#submit-for-approval")
    await expect(page.locator(".status-badge")).to_have_text("PENDING_APPROVAL")
```

### Test Data Management

```python
# tests/conftest.py

@pytest.fixture(scope="session")
def test_db(sql_warehouse):
    """Set up and tear down test schema."""
    sql_warehouse.execute("CREATE SCHEMA IF NOT EXISTS governance.data_contracts_test")
    # Run all DDL scripts against test schema
    for ddl_file in sorted(glob("schemas/ddl/*.sql")):
        sql = read_file(ddl_file).replace("data_contracts", "data_contracts_test")
        sql_warehouse.execute(sql)
    yield sql_warehouse
    sql_warehouse.execute("DROP SCHEMA governance.data_contracts_test CASCADE")

@pytest.fixture
def test_table(sql_warehouse):
    """Create a test table for DQ rule execution."""
    sql_warehouse.execute("""
        CREATE TABLE IF NOT EXISTS test_catalog.test_schema.test_table (
            id BIGINT, name STRING, email STRING, updated_at TIMESTAMP
        ) USING DELTA
    """)
    sql_warehouse.execute("""
        INSERT INTO test_catalog.test_schema.test_table VALUES
        (1, 'Alice', 'alice@test.com', current_timestamp()),
        (2, 'Bob', 'bob@test.com', current_timestamp())
    """)
    yield "test_catalog.test_schema.test_table"
    sql_warehouse.execute("DROP TABLE IF EXISTS test_catalog.test_schema.test_table")
```

### CI/CD Pipeline

```yaml
# azure-pipelines.yml
trigger:
  branches:
    include: [main, develop, feature/*]

stages:
  - stage: Test
    jobs:
      - job: UnitTests
        pool: { vmImage: 'ubuntu-latest' }
        steps:
          - script: pip install -r requirements-dev.txt
          - script: pytest tests/unit/ -v --cov=app --cov-report=xml
          - task: PublishCodeCoverageResults@1

      - job: IntegrationTests
        pool: { vmImage: 'ubuntu-latest' }
        dependsOn: UnitTests
        steps:
          - script: pip install -r requirements-dev.txt
          - script: pytest tests/integration/ -v -m integration
            env:
              DATABRICKS_HOST: $(DATABRICKS_HOST)
              DATABRICKS_TOKEN: $(DATABRICKS_TOKEN)
              TEST_WAREHOUSE_ID: $(TEST_WAREHOUSE_ID)

  - stage: Deploy_Staging
    dependsOn: Test
    condition: eq(variables['Build.SourceBranch'], 'refs/heads/develop')
    jobs:
      - job: DeployApp
        steps:
          - script: databricks bundle deploy -t staging

  - stage: E2E_Tests
    dependsOn: Deploy_Staging
    jobs:
      - job: PlaywrightTests
        steps:
          - script: pytest tests/e2e/ -v -m e2e
            env:
              APP_URL: $(STAGING_APP_URL)

  - stage: Deploy_Production
    dependsOn: E2E_Tests
    condition: eq(variables['Build.SourceBranch'], 'refs/heads/main')
    jobs:
      - job: DeployApp
        steps:
          - script: databricks bundle deploy -t production
```

---

## 9.9 Definition of Done (per Phase)

- [ ] All planned features implemented and working
- [ ] Unit test coverage ≥80% for new code
- [ ] Integration tests pass against test warehouse
- [ ] No CRITICAL or HIGH security findings
- [ ] Audit log entries verified for all state changes
- [ ] RBAC verified: each endpoint tested with correct and insufficient roles
- [ ] Documentation updated (API docs auto-generated from OpenAPI)
- [ ] Code reviewed and merged to develop
- [ ] Deployed to staging and smoke-tested
