CREATE OR REPLACE VIEW `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.v_tract_explain_predict` AS
WITH rural_ep AS (
  SELECT
    ep.census_tract_geoid,
    ROUND(ep.predicted_checkup_gap_pct_pts, 2) AS predicted_checkup_gap_pct_pts,
    ROUND(ep.baseline_prediction_value, 2) AS baseline_prediction_value,
    ep.top_feature_attributions
  FROM ML.EXPLAIN_PREDICT(
    MODEL `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.checkup_gap_model`,
    (SELECT * FROM `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.v_tract_training_features` WHERE is_rural = 1.0),
    STRUCT(3 AS top_k_features)
  ) AS ep
)
SELECT
  t.census_tract_geoid,
  acs.county_name,
  t.rural_urban_context,
  ROUND(t.checkup_gap_pct_pts, 2) AS actual_checkup_gap_pct_pts,
  IF(acs.county_name = 'Hinds County', NULL, r.predicted_checkup_gap_pct_pts) AS predicted_checkup_gap_pct_pts,
  IF(acs.county_name = 'Hinds County', NULL, r.baseline_prediction_value) AS baseline_prediction_value,
  IF(acs.county_name = 'Hinds County', CAST(NULL AS ARRAY<STRUCT<feature STRING, attribution FLOAT64>>), r.top_feature_attributions) AS top_feature_attributions
FROM `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.v_tract_training_features` AS t
INNER JOIN `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.acs_income_and_device_ownership` AS acs
  USING (census_tract_geoid)
LEFT JOIN rural_ep AS r
  USING (census_tract_geoid);
