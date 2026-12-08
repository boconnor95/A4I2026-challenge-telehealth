CREATE OR REPLACE TABLE `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.tract_planning_mart` AS
WITH closure_agg AS (
  SELECT
    census_tract_geoid,
    MIN(distance_km) AS nearest_closure_km,
    ARRAY_AGG(STRUCT(closure_event_id, closed_facility, prior_facility_type, closure_year) ORDER BY distance_km LIMIT 1)[OFFSET(0)] AS nearest_closure,
    COUNTIF(distance_km <= 25.0) AS closures_within_25km,
    COUNTIF(distance_km <= 25.0) > 0 AS within_25km_closure_zone,
    COUNTIF(distance_km <= 40.0) AS closures_within_40km
  FROM `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.v_closure_impact_tracts`
  GROUP BY census_tract_geoid
)
SELECT
  m.* EXCEPT (
    predicted_checkup_gap_pct_pts,
    model_baseline_value,
    top_attributions,
    nearest_closure_id, nearest_closure_km, nearest_closure_name, nearest_closure_type, nearest_closure_year,
    closures_within_25km, within_25km_closure_zone, closures_within_40km
  ),
  ep.predicted_checkup_gap_pct_pts,
  ep.baseline_prediction_value AS model_baseline_value,
  ep.top_feature_attributions AS top_attributions,
  IF(m.county_name = 'Hinds County', FALSE, TRUE) AS eligible_for_funding,
  c.nearest_closure.closure_event_id AS nearest_closure_id,
  c.nearest_closure_km,
  c.nearest_closure.closed_facility AS nearest_closure_name,
  c.nearest_closure.prior_facility_type AS nearest_closure_type,
  c.nearest_closure.closure_year AS nearest_closure_year,
  c.closures_within_25km,
  c.within_25km_closure_zone,
  c.closures_within_40km
FROM `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.tract_planning_mart_backup` AS m
LEFT JOIN `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.v_tract_explain_predict` AS ep
  USING (census_tract_geoid)
LEFT JOIN closure_agg AS c
  USING (census_tract_geoid);
