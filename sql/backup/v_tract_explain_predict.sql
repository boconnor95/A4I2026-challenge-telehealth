SELECT
  ep.census_tract_geoid,
  acs.county_name,
  ep.rural_urban_context,
  ROUND(ep.checkup_gap_pct_pts, 2) AS actual_checkup_gap_pct_pts,
  ROUND(ep.predicted_checkup_gap_pct_pts, 2) AS predicted_checkup_gap_pct_pts,
  ROUND(ep.baseline_prediction_value, 2) AS baseline_prediction_value,
  ep.top_feature_attributions
FROM ML.EXPLAIN_PREDICT(
  MODEL `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.checkup_gap_model`,
  (SELECT * FROM `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.v_tract_training_features`),
  STRUCT(3 AS top_k_features)
) AS ep
INNER JOIN `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.acs_income_and_device_ownership` AS acs
  USING (census_tract_geoid)
