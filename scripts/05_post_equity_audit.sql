-- ==============================================================================
-- 05_post_equity_audit.sql
-- Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity
-- Step E: Post-Output Demographic Equity Audit Query
-- ==============================================================================
-- Compares allocated / prioritized tracts against the state baseline across
-- audit_* demographic variables (Black share, Hispanic share, White share,
-- poverty rate, vehicle poverty).
-- ==============================================================================

WITH state_baseline AS (
  SELECT
    ROUND(AVG(audit_black_share), 4) AS base_black_share,
    ROUND(AVG(audit_hispanic_share), 4) AS base_hispanic_share,
    ROUND(AVG(audit_white_share), 4) AS base_white_share,
    ROUND(AVG(poverty_rate), 4) AS base_poverty_rate,
    ROUND(AVG(hh_no_vehicle_count / total_households), 4) AS base_no_vehicle_share
  FROM `a4i_telehealth.acs_income_and_device_ownership`
  WHERE state_code = 'MS'
)
SELECT * FROM state_baseline;
