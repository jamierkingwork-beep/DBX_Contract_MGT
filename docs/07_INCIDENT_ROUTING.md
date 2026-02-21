# 7. Incident Routing Design

## 7.1 Routing Chain

```
DQ Rule Failure
  │
  ├─► asset_fqn (from dq_result)
  │     │
  │     ├─► contracted_objects (lookup by asset_fqn)
  │     │     │
  │     │     └─► contract_id
  │     │           │
  │     │           ├─► contracts.owner_group_id  ──► PRIMARY ROUTE
  │     │           │
  │     │           ├─► responsibilities (role=STEWARD)  ──► CC
  │     │           │
  │     │           └─► responsibilities (role=SUPPORT)  ──► CC
  │     │
  │     └─► (No contract found) ──► Default governance group
  │
  └─► dq_incident created
        │
        ├─► Tier 1: Teams notification to owner_group
        │
        ├─► (SLA countdown starts)
        │
        ├─► Tier 2: Escalation to group manager (Entra Graph)
        │
        └─► Tier 3: Domain lead / Governance admin
```

---

## 7.2 Incident Creation

When a DQ rule fails (failure_pct > threshold_pct):

```python
def create_incident_from_result(result: DQResult, rule: DQRule, contract: Contract):
    incident = DQIncident(
        incident_id=uuid4(),
        result_id=result.result_id,
        run_id=result.run_id,
        contract_id=contract.contract_id,
        rule_id=rule.rule_id,
        asset_fqn=result.asset_fqn,
        severity=rule.severity,
        owner_group_id=contract.owner_group_id,
        status="OPEN",
        created_at=now()
    )
    save(incident)
    log_audit("INCIDENT", incident.incident_id, "CREATED")

    # Check for duplicate/existing open incident for same rule
    existing = find_open_incident(contract.contract_id, rule.rule_id)
    if existing:
        # Append to existing incident instead of creating new
        link_result_to_incident(existing.incident_id, result.result_id)
        return existing

    return incident
```

### Deduplication Rules

- Only one OPEN incident per (contract_id, rule_id) at a time.
- If an open incident exists for the same rule, the new failure is linked as an additional result.
- Incident is only created fresh if no open incident exists for that rule.

---

## 7.3 Notification Routing

### Tier 1: Immediate Notification (Teams)

Triggered immediately when incident is created.

```python
def send_tier1_notification(incident: DQIncident, contract: Contract):
    # Resolve Teams webhook for owner group
    webhook_url = get_teams_webhook(contract.owner_group_id)

    card = build_adaptive_card(
        title=f"DQ Incident: {incident.severity}",
        contract_name=contract.contract_name,
        asset=incident.asset_fqn,
        rule=get_rule(incident.rule_id).rule_name,
        failure_detail=get_result(incident.result_id).details,
        incident_url=f"{APP_URL}/incidents/{incident.incident_id}",
        actions=[
            {"title": "Acknowledge", "url": f"{APP_URL}/api/v1/incidents/{incident.incident_id}/ack"},
            {"title": "View Details", "url": f"{APP_URL}/incidents/{incident.incident_id}"}
        ]
    )

    post_to_teams(webhook_url, card)
    update_incident(incident.incident_id, notification_sent_at=now())
```

### Teams Adaptive Card Structure

```json
{
  "type": "AdaptiveCard",
  "version": "1.4",
  "body": [
    {
      "type": "Container",
      "style": "attention",
      "items": [
        {
          "type": "TextBlock",
          "text": "⚠ DQ Incident — CRITICAL",
          "weight": "bolder",
          "size": "large"
        }
      ]
    },
    {
      "type": "FactSet",
      "facts": [
        { "title": "Contract", "value": "Customer 360 Gold Contract" },
        { "title": "Asset", "value": "prod_catalog.gold.customer_360" },
        { "title": "Rule", "value": "pk_unique_customer_id" },
        { "title": "Failure", "value": "47 duplicate rows (0.003%)" },
        { "title": "Threshold", "value": "0.00% (zero tolerance)" },
        { "title": "SLA", "value": "30 min to acknowledge" }
      ]
    }
  ],
  "actions": [
    {
      "type": "Action.OpenUrl",
      "title": "Acknowledge",
      "url": "https://app-url/api/v1/incidents/{id}/ack"
    },
    {
      "type": "Action.OpenUrl",
      "title": "View in App",
      "url": "https://app-url/incidents/{id}"
    }
  ]
}
```

### Tier 2: SLA Escalation (Manager)

Triggered when `escalation_minutes` expires without acknowledgment.

```python
def check_sla_escalations():
    """Runs every 5 minutes as a scheduled task."""
    open_incidents = query("""
        SELECT i.*, s.escalation_minutes, c.owner_group_id
        FROM dq_incidents i
        JOIN contracts c ON i.contract_id = c.contract_id
        LEFT JOIN sla_definitions s ON i.contract_id = s.contract_id
        WHERE i.status = 'OPEN'
          AND i.acknowledged_at IS NULL
          AND TIMESTAMPDIFF(MINUTE, i.created_at, current_timestamp())
              > COALESCE(s.escalation_minutes, 60)
    """)

    for incident in open_incidents:
        existing_breach = find_breach(incident.incident_id)
        if existing_breach and existing_breach.escalation_tier >= 2:
            continue  # Already escalated to tier 2

        # Resolve manager from Entra Graph API
        manager = get_group_owner_or_manager(incident.owner_group_id)

        breach = create_sla_breach(
            incident_id=incident.incident_id,
            breach_type="RESOLUTION_TIME",
            escalation_tier=2,
            escalated_to=manager.upn
        )

        send_escalation_notification(
            recipient=manager.upn,
            incident=incident,
            tier=2,
            message=f"Unacknowledged DQ incident for {incident.asset_fqn}. "
                    f"Owner group has not responded in {incident.escalation_minutes} min."
        )
```

### Tier 3: Domain Lead / Governance Admin

Triggered at 2x `escalation_minutes` if still unacknowledged.

```python
        # In same check_sla_escalations():
        if minutes_elapsed > escalation_minutes * 2:
            domain_lead = get_domain_owner(contract.domain)
            create_sla_breach(tier=3, escalated_to=domain_lead)
            send_escalation_notification(recipient=domain_lead, tier=3)
```

---

## 7.4 Escalation Tier Summary

| Tier | Trigger | Recipient | Channel |
|------|---------|-----------|---------|
| 1 | Incident created | Owner group | Teams channel webhook |
| 2 | Not acknowledged after `escalation_minutes` | Group manager (Entra) | Teams DM + email |
| 3 | Not acknowledged after `2 × escalation_minutes` | Domain lead / Gov admin | Teams DM + email + audit flag |

---

## 7.5 Teams Webhook Configuration

### Per-Group Webhook Mapping

Stored in a configuration table:

```sql
CREATE TABLE governance.data_contracts.notification_config (
    config_id       STRING,         -- PK, UUID
    owner_group_id  STRING,         -- Entra group ID
    channel_type    STRING,         -- 'TEAMS_WEBHOOK', 'EMAIL', 'LOGIC_APP'
    channel_target  STRING,         -- Webhook URL or email (encrypted)
    severity_filter STRING,         -- 'ALL', 'CRITICAL', 'WARNING'
    is_active       BOOLEAN,
    created_at      TIMESTAMP,
    updated_at      TIMESTAMP
);
```

### Webhook Security

- Webhook URLs stored encrypted (Key Vault reference or column-level encryption).
- Outbound calls made via Azure Logic App (preferred) or direct HTTPS.
- Logic App provides retry, dead-letter, and audit trail.

---

## 7.6 Incident Lifecycle

```
OPEN ──► ACKNOWLEDGED ──► RESOLVED
  │            │
  │            └──► (SLA timer paused)
  │
  ├──► FALSE_POSITIVE (closes incident, logs reason)
  │
  └──► (SLA breach if not acknowledged in time)
```

### Resolution Categories

| Category | Description |
|----------|-------------|
| `UPSTREAM_DATA_ERROR` | Source system sent bad data |
| `PIPELINE_FAILURE` | ETL/transform job failed |
| `SCHEMA_DRIFT` | Unexpected schema change |
| `KNOWN_ISSUE` | Documented known issue, tracked separately |
| `FALSE_POSITIVE` | Rule too sensitive, needs tuning |
| `DATA_CORRECTED` | Manual/automated fix applied |

---

## 7.7 Role Onboarding Continuity

### Problem
When a new team member joins an Entra group, they need visibility into:
- What contracts their group owns
- What incidents are currently open
- What approvals are pending

### Solution

1. **Onboarding page** (`/onboarding`) auto-detects user's Entra groups.
2. Queries:
   ```sql
   -- Contracts owned by user's groups
   SELECT * FROM contracts
   WHERE owner_group_id IN ({user_group_ids})
   AND status IN ('ACTIVE', 'DRAFT_PENDING_REQUESTER', 'PENDING_APPROVAL');

   -- Open incidents for user's groups
   SELECT * FROM dq_incidents
   WHERE owner_group_id IN ({user_group_ids})
   AND status IN ('OPEN', 'ACKNOWLEDGED');

   -- Pending approvals (if user is in approver groups)
   SELECT * FROM contracts
   WHERE status = 'PENDING_APPROVAL'
   AND domain IN (SELECT domain FROM domain_owners WHERE group_id IN ({user_group_ids}));
   ```

3. **Group membership is authoritative.** No per-user contract assignments needed.
   When a user leaves a group, they lose access. When they join, they gain access.

4. **Handoff notes** (optional): Responsibilities table can include a `notes` field
   where outgoing members document context for incoming members.

---

## 7.8 Sequence Flow B: DQ Failure → Teams Escalation

```
Step  Actor              Action
────  ─────              ──────
 1    DQ Workflow         Scheduled job fires for contract C-123.
                          Executes rule "pk_unique_customer_id" against
                          prod_catalog.gold.customer_360.

 2    DQ Engine           Rule returns 47 duplicate rows.
                          threshold_pct = 0.0%, actual = 0.003%.
                          Result: FAILED.

 3    DQ Engine           Creates dq_result row.
                          Checks for open incident on (C-123, rule_id).
                          None found → creates dq_incident (status=OPEN).
                          Writes audit_log: INCIDENT CREATED.

 4    DQ Engine           Resolves owner: C-123 → owner_group_id = "SG-DE-Customer".
                          Looks up notification_config for "SG-DE-Customer".
                          Finds Teams webhook URL.

 5    DQ Engine           Posts Adaptive Card to Teams channel:
                          "DQ Incident CRITICAL — 47 duplicate customer_ids
                           in prod_catalog.gold.customer_360.
                           Contract: Customer 360 Gold Contract.
                           Acknowledge within 30 min."

 6    DQ Engine           Updates incident: notification_sent_at = now().
                          SLA countdown begins (30 min).

 7    (30 min pass)       SLA escalation checker runs.
                          Finds incident still OPEN + unacknowledged.
                          Queries Entra Graph for SG-DE-Customer group owner → "bob.manager@company.com".

 8    Escalation          Creates dq_sla_breach (tier=2, escalated_to=bob.manager).
                          Sends Teams DM + email to bob.manager:
                          "ESCALATION: DQ incident for customer_360 has not been
                           acknowledged. Owner group SG-DE-Customer has not responded."

 9    Team Member         Opens Teams message, clicks "Acknowledge".
                          App API sets incident status=ACKNOWLEDGED, acknowledged_at=now().
                          SLA timer paused.

10    Team Member         Investigates: finds upstream source sent duplicates.
                          Fixes pipeline, verifies data.
                          Opens /incidents/{id} in App.
                          Sets status=RESOLVED, category=UPSTREAM_DATA_ERROR,
                          notes="Duplicate records in source feed, fixed at source."

11    App API             Updates incident: resolved_at=now(), resolved_by=UPN.
                          Writes audit_log: INCIDENT RESOLVED.
                          Resolves linked dq_sla_breach record.

12    DQ Workflow          Next scheduled run: rule passes.
                          dq_result: passed=TRUE.
                          No new incident (previous one resolved).
                          Dashboard shows green for this rule.
```
