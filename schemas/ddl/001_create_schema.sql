-- ============================================================
-- Data Contract Management — Schema Setup
-- ============================================================
-- Run against Unity Catalog with appropriate privileges.
-- Replace 'governance' with your catalog name if different.
-- ============================================================

CREATE CATALOG IF NOT EXISTS governance;

CREATE SCHEMA IF NOT EXISTS governance.data_contracts
COMMENT 'Data Contract Management system tables — contracts, versions, DQ, audit';

CREATE SCHEMA IF NOT EXISTS governance.quarantine
COMMENT 'Quarantine schema for DQ-blocked rows';
