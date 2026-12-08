CREATE OR REPLACE VIEW `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.v_closure_impact_tracts` AS
SELECT
  t.census_tract_geoid,
  t.county_name,
  b.rural_urban_context,
  c.closure_event_id,
  c.facility_name AS closed_facility,
  c.prior_facility_type,
  c.city AS closed_facility_city,
  c.county_name AS closed_facility_county,
  c.closure_year,
  ROUND(ST_DISTANCE(ST_CENTROID(t.tract_geom), c.closure_geom) / 1000.0, 2) AS distance_km,
  ST_DISTANCE(ST_CENTROID(t.tract_geom), c.closure_geom) <= 25000 AS within_25km_impact_zone
FROM `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.acs_income_and_device_ownership` AS t
INNER JOIN `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.fcc_broadband_coverage_by_tract` AS b USING (census_tract_geoid)
CROSS JOIN `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.historical_facility_closures_10yr` AS c
WHERE c.closure_event_id IN ('CLS-MS-01', 'CLS-MS-02');
