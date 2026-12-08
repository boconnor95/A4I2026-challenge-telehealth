-- ==============================================================================
-- 03_ml_explain_predict.sql
-- Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity
-- Step C: Extract Local Feature Attributions (Top 3 Barriers per Tract)
-- ==============================================================================

SELECT
  census_tract_geoid,
  rural_urban_context,
  ROUND(checkup_gap_pct_pts, 2) AS actual_gap_pts,
  ROUND(predicted_checkup_gap_pct_pts, 2) AS predicted_gap_pts,
  top_feature_attributions[SAFE_OFFSET(0)].feature AS top_barrier_1,
  ROUND(top_feature_attributions[SAFE_OFFSET(0)].attribution, 3) AS barrier_1_weight,
  top_feature_attributions[SAFE_OFFSET(1)].feature AS top_barrier_2,
  ROUND(top_feature_attributions[SAFE_OFFSET(1)].attribution, 3) AS barrier_2_weight,
  top_feature_attributions[SAFE_OFFSET(2)].feature AS top_barrier_3,
  ROUND(top_feature_attributions[SAFE_OFFSET(2)].attribution, 3) AS barrier_3_weight,
  unserved_bsl_share,
  cellular_only_share,
  no_device_share,
  no_vehicle_share,
  nearest_safety_net_km
FROM ML.EXPLAIN_PREDICT(
  MODEL `a4i_telehealth.checkup_gap_model`,
  (SELECT * FROM `a4i_telehealth.v_tract_training_features`),
  STRUCT(3 AS top_k_features)
)
ORDER BY predicted_checkup_gap_pct_pts DESC;
