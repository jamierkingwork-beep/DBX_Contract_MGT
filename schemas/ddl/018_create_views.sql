-- ============================================================
-- Reporting Views
-- ============================================================

-- Contract-level DQ health (last 7 days)
CREATE OR REPLACE VIEW governance.data_contracts.vw_dq_contract_health AS
SELECT
    c.contract_id,
    c.contract_name,
    c.domain,
    c.data_product,
    c.owner_group_id,
    c.owner_group_name,
    c.status AS contract_status,
    COUNT(DISTINCT r.run_id) AS total_runs_7d,
    SUM(CASE WHEN dr.passed THEN 1 ELSE 0 END) AS passed_checks,
    SUM(CASE WHEN NOT dr.passed THEN 1 ELSE 0 END) AS failed_checks,
    ROUND(
        SUM(CASE WHEN dr.passed THEN 1 ELSE 0 END) * 100.0 /
        NULLIF(COUNT(*), 0), 2
    ) AS pass_rate_pct,
    COUNT(DISTINCT CASE WHEN i.status = 'OPEN' THEN i.incident_id END) AS open_incidents
FROM governance.data_contracts.contracts c
LEFT JOIN governance.data_contracts.dq_rule_runs r
    ON c.contract_id = r.contract_id
    AND r.started_at >= current_date() - INTERVAL 7 DAYS
LEFT JOIN governance.data_contracts.dq_results dr
    ON r.run_id = dr.run_id
LEFT JOIN governance.data_contracts.dq_incidents i
    ON c.contract_id = i.contract_id
    AND i.status = 'OPEN'
WHERE c.status = 'ACTIVE'
GROUP BY c.contract_id, c.contract_name, c.domain, c.data_product,
         c.owner_group_id, c.owner_group_name, c.status;

-- Daily DQ trend (for sparkline charts)
CREATE OR REPLACE VIEW governance.data_contracts.vw_dq_daily_trend AS
SELECT
    c.contract_id,
    c.contract_name,
    DATE(r.started_at) AS run_date,
    COUNT(*) AS total_checks,
    SUM(CASE WHEN dr.passed THEN 1 ELSE 0 END) AS passed_checks,
    ROUND(
        SUM(CASE WHEN dr.passed THEN 1 ELSE 0 END) * 100.0 /
        NULLIF(COUNT(*), 0), 2
    ) AS daily_pass_rate
FROM governance.data_contracts.contracts c
JOIN governance.data_contracts.dq_rule_runs r ON c.contract_id = r.contract_id
JOIN governance.data_contracts.dq_results dr ON r.run_id = dr.run_id
WHERE r.started_at >= current_date() - INTERVAL 30 DAYS
GROUP BY c.contract_id, c.contract_name, DATE(r.started_at);

-- Contract library view (denormalized for search)
CREATE OR REPLACE VIEW governance.data_contracts.vw_contract_library AS
SELECT
    c.contract_id,
    c.contract_name,
    c.domain,
    c.data_product,
    c.purpose,
    c.status,
    c.owner_group_id,
    c.owner_group_name,
    c.created_by,
    c.created_at,
    c.updated_at,
    c.approved_by,
    c.approved_at,
    c.activated_at,
    cv.version_number AS current_version,
    COUNT(DISTINCT co.object_id) AS object_count,
    COUNT(DISTINCT dr.rule_id) AS rule_count,
    COLLECT_SET(co.asset_fqn) AS contracted_assets
FROM governance.data_contracts.contracts c
LEFT JOIN governance.data_contracts.contract_versions cv
    ON c.current_version_id = cv.version_id
LEFT JOIN governance.data_contracts.contracted_objects co
    ON c.contract_id = co.contract_id
    AND co.version_id = c.current_version_id
LEFT JOIN governance.data_contracts.dq_rules dr
    ON c.contract_id = dr.contract_id
    AND dr.version_id = c.current_version_id
    AND dr.enabled = TRUE
GROUP BY c.contract_id, c.contract_name, c.domain, c.data_product,
         c.purpose, c.status, c.owner_group_id, c.owner_group_name,
         c.created_by, c.created_at, c.updated_at, c.approved_by,
         c.approved_at, c.activated_at, cv.version_number;

-- Onboarding view: contracts and incidents per owner group
CREATE OR REPLACE VIEW governance.data_contracts.vw_group_onboarding AS
SELECT
    c.owner_group_id,
    c.owner_group_name,
    c.contract_id,
    c.contract_name,
    c.domain,
    c.status,
    COUNT(DISTINCT CASE WHEN i.status = 'OPEN' THEN i.incident_id END) AS open_incidents,
    COUNT(DISTINCT CASE WHEN i.status = 'ACKNOWLEDGED' THEN i.incident_id END) AS ack_incidents,
    EXISTS(
        SELECT 1 FROM governance.data_contracts.contracts p
        WHERE p.owner_group_id = c.owner_group_id
        AND p.status = 'PENDING_APPROVAL'
    ) AS has_pending_approvals
FROM governance.data_contracts.contracts c
LEFT JOIN governance.data_contracts.dq_incidents i
    ON c.contract_id = i.contract_id
    AND i.status IN ('OPEN', 'ACKNOWLEDGED')
WHERE c.status IN ('ACTIVE', 'DRAFT_PENDING_REQUESTER', 'PENDING_APPROVAL', 'APPROVED')
GROUP BY c.owner_group_id, c.owner_group_name, c.contract_id,
         c.contract_name, c.domain, c.status;
