# Data Contract Management System — Solution Blueprint

## Executive Summary

A Databricks-native system for creating, approving, enforcing, and governing
data contracts across the enterprise lakehouse.  Every contract is versioned,
machine-readable (`contract_spec` JSON), auditable, and tied to the change
record that triggered it (ADO work item).  Contracts travel with Entra ID
groups—not individuals—so ownership is durable across team changes.

---

## Architecture Overview

```
┌─────────────────────────────────────────────────────────────────────┐
│                        AZURE DEVOPS (ADO)                          │
│  Work Item ──► "Data Contract Required" toggle                     │
│                  │                                                  │
│                  ▼                                                  │
│         ADO Service Hook / Pipeline Task                           │
└──────────┬──────────────────────────────────────────────────────────┘
           │  POST /api/v1/drafts  (work_item_id, work_item_url)
           ▼
┌─────────────────────────────────────────────────────────────────────┐
│              DATABRICKS APP  (Flask / Dash)                        │
│  ┌──────────┐  ┌───────────┐  ┌──────────┐  ┌───────────────────┐ │
│  │ Contract │  │  Draft    │  │ Approval │  │  Contract Library │ │
│  │ Wizard   │  │  Prefill  │  │ Workflow │  │  & Dashboards     │ │
│  └────┬─────┘  └────┬──────┘  └────┬─────┘  └───────────────────┘ │
│       │              │              │                               │
│       ▼              ▼              ▼                               │
│  ┌─────────────────────────────────────────────────────────┐       │
│  │            Backend API (FastAPI on Databricks Apps)      │       │
│  └────────────────────────┬────────────────────────────────┘       │
└───────────────────────────┼─────────────────────────────────────────┘
                            │  Databricks SQL via dbsql connector
                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│                    UNITY CATALOG (UC)                               │
│                                                                     │
│  catalog: governance                                                │
│  schema:  data_contracts                                            │
│  ┌────────────────────────────────────────────────────────────────┐ │
│  │ contracts │ contract_versions │ contracted_objects │ dq_rules  │ │
│  │ schema_expectations │ sla_definitions │ responsibilities      │ │
│  │ work_item_links │ draft_sessions │ audit_log                  │ │
│  │ dq_rule_runs │ dq_results │ dq_incidents │ dq_sla_breaches   │ │
│  │ llm_prompt_registry │ llm_call_log                            │ │
│  └────────────────────────────────────────────────────────────────┘ │
│                                                                     │
│  UC Tags/Properties stamped on contracted objects:                  │
│    data_contract_id, owner_group_id, contract_version              │
└─────────────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────────────┐
│               DQ ENFORCEMENT LAYER                                  │
│  Databricks Workflows (scheduled) → run DQ rules per contract      │
│  Results → dq_rule_runs / dq_results / dq_incidents                │
│  SLA breach detection → dq_sla_breaches                            │
│  Optional quarantine → quarantine schema / flagged rows            │
└──────────┬──────────────────────────────────────────────────────────┘
           │
           ▼
┌─────────────────────────────────────────────────────────────────────┐
│               INCIDENT ROUTING                                      │
│  asset_fqn → contract_id → owner_group → Teams webhook             │
│  SLA countdown → escalation tiers → manager lookup via Entra       │
└─────────────────────────────────────────────────────────────────────┘
```

---

## Key Design Decisions

| Decision | Choice | Rationale |
|----------|--------|-----------|
| App framework | FastAPI + Jinja2/HTMX on Databricks Apps | Databricks-native hosting, low JS overhead, SSR for security |
| Data store | Delta tables in Unity Catalog | Single governance plane, lineage, ACID, time travel |
| Identity | Entra ID SSO via Databricks SCIM + App proxy | Group-first ownership, zero custom user stores |
| LLM integration | Databricks Model Serving (Foundation Model API) | Approved endpoint, audit-logged, token-scoped |
| DQ execution | Databricks Workflows + SQL-based rules + optional DLT expectations | Scheduler-native, testable, no external deps |
| ADO integration | ADO Service Hooks → App API + ADO REST API callbacks | Bidirectional, event-driven |
| Notifications | MS Teams incoming webhooks via Azure Logic App | Enterprise-standard, Entra-secured |

---

## Assumptions

1. A dedicated Unity Catalog catalog `governance` (or similar) exists or can be created.
2. Databricks Apps (GA) is enabled in the workspace.
3. A Databricks SQL Warehouse is available for API queries.
4. ADO project admin can configure service hooks and custom fields.
5. An approved LLM endpoint (e.g., Databricks Foundation Model API or Azure OpenAI via Model Serving) is available.
6. Teams incoming webhook or Logic App connector is permissible.
7. dbt projects produce `manifest.json` accessible from the Databricks workspace (DBFS/Volumes/Repos).

---

## Document Index

| # | Document | Description |
|---|----------|-------------|
| 1 | `01_DATA_MODEL.md` | Unity Catalog table schemas |
| 2 | `02_CONTRACT_SPEC.md` | Example contract_spec JSON |
| 3 | `03_APP_SPECIFICATION.md` | UI pages, workflows, roles |
| 4 | `04_API_DESIGN.md` | Backend endpoints & payloads |
| 5 | `05_AUTOMATION_FLOWS.md` | ADO integration + UC stamping |
| 6 | `06_DQ_ENFORCEABILITY.md` | Rule storage, execution, results |
| 7 | `07_INCIDENT_ROUTING.md` | Failure → notification → escalation |
| 8 | `08_SECURITY_GOVERNANCE.md` | RBAC, secrets, LLM governance, audit |
| 9 | `09_IMPLEMENTATION_PLAN.md` | Phased plan + testing strategy |
