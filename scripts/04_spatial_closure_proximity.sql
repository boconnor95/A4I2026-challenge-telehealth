-- ==============================================================================
-- 04_spatial_closure_proximity.sql
-- Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity
-- Step D: Spatial Proximity Query (25 km Buffer from 18 Delta Closures)
-- ==============================================================================

CREATE OR REPLACE TABLE `a4i_telehealth.tract_closure_proximity` AS
SELECT
  a.census_tract_geoid,
  a.county_name,
  c.facility_name AS closed_facility_name,
  c.closure_year,
  c.prior_facility_type AS closed_facility_type,
  ROUND(ST_DISTANCE(ST_CENTROID(a.tract_geom), c.closure_geom) / 1000.0, 2) AS distance_to_closure_km
FROM `a4i_telehealth.acs_income_and_device_ownership` a
CROSS JOIN `a4i_telehealth.historical_facility_closures_10yr` c
WHERE ST_DISTANCE(ST_CENTROID(a.tract_geom), c.closure_geom) <= 25000;
