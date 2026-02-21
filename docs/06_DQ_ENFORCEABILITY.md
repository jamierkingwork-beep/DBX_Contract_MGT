# 6. Contract Enforceability — DQ Rule Storage, Execution & Results

## 6.1 Design Principles

1. **Rules are data, not code.** Stored in Delta tables, versioned with the contract.
2. **Execution is SQL-native.** Rules are SQL expressions run against a SQL Warehouse.
3. **Results are immutable.** Every run produces append-only result rows.
4. **Incidents are raised automatically** when thresholds are breached.
5. **Quarantine is optional** and opt-in per rule (`is_blocking = TRUE`).

---

## 6.2 Rule Storage

Rules live in `governance.data_contracts.dq_rules` (see Data Model doc).

### Rule Types & Expression Conventions

| Rule Type | Expression Convention | Example |
|-----------|----------------------|---------|
| `NOT_NULL` | SELECT rows WHERE col IS NULL | `SELECT * FROM {fqn} WHERE customer_id IS NULL` |
| `UNIQUE` | SELECT col, COUNT(*) HAVING count > 1 | `SELECT customer_id, COUNT(*) c FROM {fqn} GROUP BY 1 HAVING c > 1` |
| `RANGE` | SELECT rows outside range | `SELECT * FROM {fqn} WHERE age < 0 OR age > 150` |
| `REGEX` | SELECT rows not matching pattern | `SELECT * FROM {fqn} WHERE email NOT RLIKE '^[^@]+@[^@]+$'` |
| `REFERENTIAL` | SELECT orphan rows | `SELECT a.* FROM {fqn} a LEFT JOIN {ref_fqn} b ON a.fk = b.pk WHERE b.pk IS NULL` |
| `CUSTOM_SQL` | Any SQL returning failing rows | User-defined |
| `FRESHNESS` | SELECT 1/0 based on staleness | `SELECT CASE WHEN MAX(ts) < current_timestamp() - INTERVAL 2 HOURS THEN 1 ELSE 0 END FROM {fqn}` |

### Expression Parameterization

Rule expressions use `{fqn}` as a placeholder replaced at runtime with the actual
`asset_fqn` from the contracted object. This allows rules to be portable if tables
are renamed or promoted across environments.

```sql
-- Stored expression
SELECT customer_id, COUNT(*) c FROM {fqn} GROUP BY 1 HAVING c > 1

-- Runtime substitution
SELECT customer_id, COUNT(*) c FROM prod_catalog.gold.customer_360 GROUP BY 1 HAVING c > 1
```

---

## 6.3 DQ Execution Engine

### Architecture

```
┌──────────────────────────────────────────────────┐
│         Databricks Workflow (Scheduled)           │
│                                                    │
│  1. Query active contracts + enabled rules         │
│  2. For each contract:                             │
│     a. Create dq_rule_run                          │
│     b. For each rule:                              │
│        - Substitute {fqn}                          │
│        - Execute rule SQL on SQL Warehouse         │
│        - Count failures, compute %                 │
│        - Write dq_result                           │
│        - If threshold breached → create incident   │
│        - If is_blocking → trigger quarantine       │
│     c. Update dq_rule_run summary                  │
│  3. Run SLA freshness checks                       │
│  4. Process SLA breaches                           │
└──────────────────────────────────────────────────┘
```

### Execution Schedule

| Tier | Schedule | Scope |
|------|----------|-------|
| Critical contracts | Every 30 min | Contracts tagged `CRITICAL` |
| Standard contracts | Every 2 hours | All `ACTIVE` contracts |
| On-demand | Manual trigger | Any single contract |
| Pipeline-triggered | Post-pipeline | Contracts linked to completed pipelines |

### Execution Flow (Pseudocode)

```python
def run_dq_for_contract(contract_id: str, triggered_by: str):
    contract = get_contract(contract_id)
    version = get_current_version(contract_id)
    rules = get_enabled_rules(contract_id, version.version_id)

    run = create_dq_rule_run(
        contract_id=contract_id,
        version_id=version.version_id,
        triggered_by=triggered_by,
        total_rules=len(rules)
    )

    passed = 0
    failed = 0

    for rule in rules:
        obj = get_contracted_object(rule.object_id)
        expression = rule.rule_expression.replace("{fqn}", obj.asset_fqn)

        try:
            if rule.rule_type == "FRESHNESS":
                result_val = execute_scalar(expression)
                is_pass = (result_val == 0)
                failure_count = result_val
                total_count = 1
            else:
                failing_rows = execute_query(expression)
                failure_count = len(failing_rows)
                total_count = get_row_count(obj.asset_fqn)
                failure_pct = (failure_count / total_count * 100) if total_count > 0 else 0
                is_pass = failure_pct <= rule.threshold_pct

            result = create_dq_result(
                run_id=run.run_id,
                rule_id=rule.rule_id,
                contract_id=contract_id,
                object_id=rule.object_id,
                asset_fqn=obj.asset_fqn,
                passed=is_pass,
                failure_row_count=failure_count,
                total_row_count=total_count,
                failure_pct=failure_pct,
                details=sample_failures(failing_rows, limit=5, redact_pii=True)
            )

            if is_pass:
                passed += 1
            else:
                failed += 1
                incident = create_dq_incident(
                    result_id=result.result_id,
                    run_id=run.run_id,
                    contract_id=contract_id,
                    rule_id=rule.rule_id,
                    asset_fqn=obj.asset_fqn,
                    severity=rule.severity,
                    owner_group_id=contract.owner_group_id
                )
                send_incident_notification(incident)

                if rule.is_blocking:
                    trigger_quarantine(obj.asset_fqn, run.run_id, rule.rule_id)

        except Exception as e:
            create_dq_result(
                run_id=run.run_id,
                rule_id=rule.rule_id,
                passed=False,
                details={"error": str(e)}
            )
            failed += 1

    update_dq_rule_run(run.run_id, passed=passed, failed=failed, status="COMPLETED")
```

---

## 6.4 SLA Enforcement

### Freshness SLA Check

Runs as part of the scheduled DQ workflow:

```sql
-- For each contract with FRESHNESS SLA:
WITH freshness AS (
    SELECT
        co.asset_fqn,
        sd.target_value AS max_staleness_minutes,
        sd.escalation_minutes,
        MAX(t.last_updated_at) AS latest_row_ts,
        TIMESTAMPDIFF(MINUTE, MAX(t.last_updated_at), current_timestamp()) AS staleness_minutes
    FROM governance.data_contracts.contracted_objects co
    JOIN governance.data_contracts.sla_definitions sd
        ON co.contract_id = sd.contract_id
        AND (sd.object_id = co.object_id OR sd.object_id IS NULL)
    JOIN {asset_fqn} t ON 1=1  -- dynamic per object
    WHERE sd.sla_type = 'FRESHNESS'
      AND co.contract_id = '{contract_id}'
    GROUP BY 1, 2, 3
)
SELECT * FROM freshness
WHERE staleness_minutes > CAST(max_staleness_minutes AS INT)
```

### SLA Breach Escalation

When `staleness_minutes > max_staleness_minutes + escalation_minutes`:

1. Create `dq_sla_breach` record (escalation_tier = 1).
2. Notify owner_group via Teams.
3. If still unresolved after 2x escalation_minutes → escalation_tier = 2 (manager via Entra).
4. If still unresolved after 3x → escalation_tier = 3 (domain lead).

---

## 6.5 Quarantine Handling (Optional)

### Strategy A: Quarantine Schema (Recommended)

For `is_blocking = TRUE` rules that fail:

1. Create a quarantine view/table in a dedicated schema:
   ```sql
   CREATE OR REPLACE TABLE governance.quarantine.{table_name}_{run_id} AS
   SELECT *, '{rule_id}' AS quarantine_rule_id, current_timestamp() AS quarantined_at
   FROM {asset_fqn}
   WHERE {rule_failing_condition}
   ```

2. Optionally, create a "clean" view that excludes quarantined rows:
   ```sql
   CREATE OR REPLACE VIEW governance.clean.{table_name} AS
   SELECT * FROM {asset_fqn}
   WHERE NOT EXISTS (
       SELECT 1 FROM governance.quarantine.{table_name}_latest q
       WHERE q.pk_col = {asset_fqn}.pk_col
   )
   ```

3. Consumers can switch to the clean view while issues are resolved.

### Strategy B: Flag-Based Quarantine

Add a `_dq_quarantined` boolean column to the source table:
```sql
ALTER TABLE {asset_fqn} ADD COLUMN _dq_quarantined BOOLEAN DEFAULT FALSE;

UPDATE {asset_fqn}
SET _dq_quarantined = TRUE
WHERE {rule_failing_condition};
```

Consumers filter: `WHERE _dq_quarantined = FALSE`.

### Quarantine Cleanup

- Quarantine records are auto-deleted after incident resolution.
- Retention: 30 days max for quarantine tables.
- Cleanup job runs daily as part of DQ workflow.

---

## 6.6 DQ Results Reporting

### Aggregated Views (materialized as Delta tables or views)

```sql
-- Contract-level DQ health (last 7 days)
CREATE OR REPLACE VIEW governance.data_contracts.vw_dq_contract_health AS
SELECT
    c.contract_id,
    c.contract_name,
    c.domain,
    c.owner_group_name,
    COUNT(DISTINCT r.run_id) AS total_runs_7d,
    SUM(CASE WHEN dr.passed THEN 1 ELSE 0 END) AS passed_checks,
    SUM(CASE WHEN NOT dr.passed THEN 1 ELSE 0 END) AS failed_checks,
    ROUND(SUM(CASE WHEN dr.passed THEN 1 ELSE 0 END) * 100.0 /
          NULLIF(COUNT(*), 0), 2) AS pass_rate_pct,
    COUNT(DISTINCT i.incident_id) AS open_incidents
FROM governance.data_contracts.contracts c
JOIN governance.data_contracts.dq_rule_runs r ON c.contract_id = r.contract_id
JOIN governance.data_contracts.dq_results dr ON r.run_id = dr.run_id
LEFT JOIN governance.data_contracts.dq_incidents i
    ON c.contract_id = i.contract_id AND i.status = 'OPEN'
WHERE r.started_at >= current_date() - INTERVAL 7 DAYS
    AND c.status = 'ACTIVE'
GROUP BY 1, 2, 3, 4;
```

### DQ Trend (for sparkline charts)

```sql
CREATE OR REPLACE VIEW governance.data_contracts.vw_dq_daily_trend AS
SELECT
    c.contract_id,
    DATE(r.started_at) AS run_date,
    ROUND(SUM(CASE WHEN dr.passed THEN 1 ELSE 0 END) * 100.0 /
          NULLIF(COUNT(*), 0), 2) AS daily_pass_rate
FROM governance.data_contracts.contracts c
JOIN governance.data_contracts.dq_rule_runs r ON c.contract_id = r.contract_id
JOIN governance.data_contracts.dq_results dr ON r.run_id = dr.run_id
WHERE r.started_at >= current_date() - INTERVAL 30 DAYS
GROUP BY 1, 2;
```

---

## 6.7 Integration with dbt

For teams using dbt, DQ rules can optionally be generated from dbt test definitions:

```python
def import_dbt_tests_as_rules(manifest_path: str, contract_id: str):
    """Parse dbt manifest.json and create DQ rules from test nodes."""
    manifest = load_json(manifest_path)

    for node_id, node in manifest['nodes'].items():
        if node['resource_type'] != 'test':
            continue

        # Map dbt test type to contract rule type
        rule_type_map = {
            'not_null': 'NOT_NULL',
            'unique': 'UNIQUE',
            'accepted_values': 'RANGE',
            'relationships': 'REFERENTIAL'
        }

        test_name = node.get('test_metadata', {}).get('name', 'custom')
        rule_type = rule_type_map.get(test_name, 'CUSTOM_SQL')

        create_dq_rule(
            contract_id=contract_id,
            rule_name=f"dbt_{node['name']}",
            rule_type=rule_type,
            rule_expression=node['compiled_code'],
            severity='WARNING',
            threshold_pct=0.0,
            ai_suggested=True  # Marked as suggestion until confirmed
        )
```
