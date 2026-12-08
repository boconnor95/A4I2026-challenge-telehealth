-- =============================================================================
-- Apply Native BigQuery Column Descriptions to `ms_a4i_telehealth` Base Tables
-- Project: qwiklabs-gcp-00-bf8ffd42eeb5
-- Dataset: ms_a4i_telehealth (Mississippi, FIPS 28)
--
-- Purpose:
--   Attaches column-level metadata directly in BigQuery so BigQuery MCP servers,
--   ADK/Data Agents, and `INFORMATION_SCHEMA.COLUMN_FIELD_PATHS` queries receive
--   exact column meanings, units/scales, and leakage/audit guardrails.
--
-- Run via BigQuery UI or:
--   bq query --use_legacy_sql=false < sql/02_apply_column_descriptions.sql
-- =============================================================================

-- 1. cdc_tract_health_utilization (13 columns)
ALTER TABLE `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.cdc_tract_health_utilization`
  ALTER COLUMN census_tract_geoid SET OPTIONS (description="Primary key. 11-character Census tract GEOID (STRING, leading zeros preserved, MS starts with '28'). Join key across CDC, ACS, and FCC tables."),
  ALTER COLUMN state_code SET OPTIONS (description="Two-letter USPS state postal code ('MS' for Mississippi)."),
  ALTER COLUMN county_name SET OPTIONS (description="County name (e.g., Leflore County, Hinds County)."),
  ALTER COLUMN measurement_year SET OPTIONS (description="CDC PLACES surveillance measurement year (2023)."),
  ALTER COLUMN adults_18plus_count SET OPTIONS (description="Estimated adult population aged 18+ residing in the census tract."),
  ALTER COLUMN routine_checkup_within_1yr_pct SET OPTIONS (description="Empirical CDC PLACES proportion [0.0-1.0] of adults 18+ with a routine doctor checkup in the past year (CHECKUP). EXCLUDE FROM ML TRAINING (causes R^2=1.0 target leakage with checkup_gap_pct_pts)."),
  ALTER COLUMN state_mean_checkup_pct SET OPTIONS (description="Mean routine_checkup_within_1yr_pct across all tracts in the state (~0.836 for MS), stored as a [0.0-1.0] proportion. EXCLUDE FROM ML TRAINING (target leakage)."),
  ALTER COLUMN checkup_gap_pct_pts SET OPTIONS (description="ML TARGET VARIABLE in percentage points: (state_mean_checkup_pct - routine_checkup_within_1yr_pct) * 100. Positive (>0) means lower checkup rate than state mean (worse preventive care utilization)."),
  ALTER COLUMN uninsured_adults_pct SET OPTIONS (description="Empirical CDC PLACES proportion [0.0-1.0] of adults aged 18-64 without health insurance (ACCESS2). Valid ML feature."),
  ALTER COLUMN diabetes_pct SET OPTIONS (description="Empirical CDC PLACES proportion [0.0-1.0] of adults 18+ diagnosed with diabetes (DIABETES). Used in v_tract_features_keyed and checkup_gap_boosted_tree."),
  ALTER COLUMN hypertension_pct SET OPTIONS (description="Empirical CDC PLACES proportion [0.0-1.0] of adults 18+ diagnosed with high blood pressure (BPHIGH)."),
  ALTER COLUMN disability_pct SET OPTIONS (description="Empirical CDC PLACES proportion [0.0-1.0] of adults 18+ with any disability (DISABILITY)."),
  ALTER COLUMN data_provenance SET OPTIONS (description="Provenance tag documenting 100% real empirical CDC PLACES (cwsq-ngmh) origin.");

-- 2. acs_income_and_device_ownership (26 columns)
ALTER TABLE `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.acs_income_and_device_ownership`
  ALTER COLUMN census_tract_geoid SET OPTIONS (description="Primary key. 11-character Census tract GEOID (STRING). Join key across CDC, ACS, and FCC tables."),
  ALTER COLUMN state_code SET OPTIONS (description="Two-letter USPS state postal code ('MS')."),
  ALTER COLUMN county_fips SET OPTIONS (description="5-character state+county FIPS code (STRING, leading zeros preserved)."),
  ALTER COLUMN county_name SET OPTIONS (description="County name."),
  ALTER COLUMN total_population SET OPTIONS (description="Total resident population of the census tract (US Census ACS 5-Year)."),
  ALTER COLUMN total_households SET OPTIONS (description="Total occupied households; denominator for computing no_internet_share, cellular_only_share, no_device_share, and no_vehicle_share."),
  ALTER COLUMN median_household_income SET OPTIONS (description="Estimated median annual household income in USD."),
  ALTER COLUMN population_below_poverty_count SET OPTIONS (description="Count of residents living below the federal poverty level."),
  ALTER COLUMN poverty_status_denom_count SET OPTIONS (description="Population for whom poverty status is determined (denominator for poverty_rate)."),
  ALTER COLUMN hh_wireline_broadband_count SET OPTIONS (description="Count of households with a fixed wireline broadband subscription (fiber, cable, or DSL)."),
  ALTER COLUMN hh_cellular_data_only_count SET OPTIONS (description="Count of households relying exclusively on a cellular/smartphone data plan with no home wireline internet. Divide by total_households for cellular_only_share."),
  ALTER COLUMN hh_no_internet_access_count SET OPTIONS (description="Count of households with no internet subscription of any kind at home. Divide by total_households for no_internet_share."),
  ALTER COLUMN hh_no_computing_device_count SET OPTIONS (description="Count of households with no desktop, laptop, tablet, or smartphone. Divide by total_households for no_device_share."),
  ALTER COLUMN hh_no_vehicle_count SET OPTIONS (description="Count of households with zero vehicles available. Divide by total_households for no_vehicle_share."),
  ALTER COLUMN poverty_rate SET OPTIONS (description="Proportion [0.0-1.0] of tract population below the federal poverty level. Valid ML feature."),
  ALTER COLUMN no_vehicle_rate SET OPTIONS (description="Proportion [0.0-1.0] of households with zero vehicles available. Key indicator of physical transit barriers after facility closures."),
  ALTER COLUMN assistance_rate SET OPTIONS (description="Proportion [0.0-1.0] of households receiving public assistance / SNAP benefits."),
  ALTER COLUMN audit_black_share SET OPTIONS (description="Proportion [0.0-1.0] of tract population identifying as Black/African American. POST-HOC EQUITY AUDIT ONLY — NEVER include in ML training or triage."),
  ALTER COLUMN audit_hispanic_share SET OPTIONS (description="Proportion [0.0-1.0] of tract population identifying as Hispanic/Latino. POST-HOC EQUITY AUDIT ONLY — NEVER include in ML training or triage."),
  ALTER COLUMN audit_asian_share SET OPTIONS (description="Proportion [0.0-1.0] of tract population identifying as Asian. POST-HOC EQUITY AUDIT ONLY — NEVER include in ML training or triage."),
  ALTER COLUMN audit_indigenous_share SET OPTIONS (description="Proportion [0.0-1.0] of tract population identifying as American Indian/Alaska Native. POST-HOC EQUITY AUDIT ONLY — NEVER include in ML training or triage."),
  ALTER COLUMN audit_white_share SET OPTIONS (description="Proportion [0.0-1.0] of tract population identifying as White (non-Hispanic). POST-HOC EQUITY AUDIT ONLY — NEVER include in ML training or triage."),
  ALTER COLUMN latitude SET OPTIONS (description="Census tract centroid latitude in WGS84 degrees."),
  ALTER COLUMN longitude SET OPTIONS (description="Census tract centroid longitude in WGS84 degrees."),
  ALTER COLUMN data_provenance SET OPTIONS (description="Provenance tag documenting empirical US Census ACS 5-Year + TIGER/Line origin."),
  ALTER COLUMN tract_geom SET OPTIONS (description="Native BigQuery GEOGRAPHY polygon of the census tract boundary (WGS84). Use ST_CENTROID(tract_geom) or ST_DISTANCE(tract_geom, ...) / 1000.0 for km.");

-- 3. fcc_broadband_coverage_by_tract (14 columns)
ALTER TABLE `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.fcc_broadband_coverage_by_tract`
  ALTER COLUMN census_tract_geoid SET OPTIONS (description="Primary key. 11-character Census tract GEOID (STRING). Join key across CDC, ACS, and FCC tables."),
  ALTER COLUMN state_code SET OPTIONS (description="Two-letter USPS state postal code ('MS')."),
  ALTER COLUMN county_fips SET OPTIONS (description="5-character state+county FIPS code (STRING)."),
  ALTER COLUMN county_name SET OPTIONS (description="County name."),
  ALTER COLUMN rural_urban_context SET OPTIONS (description="Study stratum: 'Rural' (47 MS Delta tracts) or 'Urban Comparator' (18 Hinds County tracts). Valid categorical ML feature."),
  ALTER COLUMN total_bsl_locations SET OPTIONS (description="[Modeled] Total Broadband Serviceable Locations (BSLs) in the tract; denominator for unserved_bsl_share and underserved_bsl_share."),
  ALTER COLUMN unserved_bsl_under_25_3_count SET OPTIONS (description="[Modeled] BSLs lacking 25/3 Mbps wireline broadband (cannot sustain reliable two-way HD video telehealth). Divide by total_bsl_locations for unserved_bsl_share."),
  ALTER COLUMN underserved_bsl_25_3_to_100_20_count SET OPTIONS (description="[Modeled] BSLs with 25/3 Mbps to <100/20 Mbps service. Divide by total_bsl_locations for underserved_bsl_share."),
  ALTER COLUMN fiber_bsl_count SET OPTIONS (description="[Modeled] BSLs with fiber-to-the-premises availability."),
  ALTER COLUMN cable_dsl_bsl_count SET OPTIONS (description="[Modeled] BSLs with cable or DSL wireline availability."),
  ALTER COLUMN fixed_wireless_bsl_count SET OPTIONS (description="[Modeled] BSLs with terrestrial fixed wireless availability."),
  ALTER COLUMN satellite_only_bsl_count SET OPTIONS (description="[Modeled] BSLs reachable only via satellite. EXACT COLLINEARITY WARNING: identical to unserved_bsl_under_25_3_count on 65/65 rows — EXCLUDE from BQML."),
  ALTER COLUMN isp_provider_count SET OPTIONS (description="[Modeled] Count of distinct internet service providers operating in the tract."),
  ALTER COLUMN data_provenance SET OPTIONS (description="Provenance tag explicitly marking [Modeled] FCC BDC benchmark calibration.");

-- 4. active_health_facilities_registry (14 columns)
ALTER TABLE `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.active_health_facilities_registry`
  ALTER COLUMN facility_npi SET OPTIONS (description="Primary key. Unique 10-digit CMS Type-2 organizational National Provider Identifier (STRING; zero individual clinicians)."),
  ALTER COLUMN state_code SET OPTIONS (description="Two-letter USPS state postal code ('MS')."),
  ALTER COLUMN county_name SET OPTIONS (description="County where the facility is located."),
  ALTER COLUMN city SET OPTIONS (description="City where the facility is located."),
  ALTER COLUMN zip_code SET OPTIONS (description="5-character postal ZIP code (STRING)."),
  ALTER COLUMN facility_name SET OPTIONS (description="Legal/operating name of the healthcare organization."),
  ALTER COLUMN taxonomy_code SET OPTIONS (description="Self-reported CMS NPPES NUCC taxonomy code (e.g., 282NC0060X = CAH; note University of Mississippi Medical Center self-reports 282NC0060X)."),
  ALTER COLUMN facility_type SET OPTIONS (description="Facility classification: CAH, FQHC, General Acute Care Hospital, Outpatient Community Health Clinic, or RHC."),
  ALTER COLUMN hpsa_primary_care_score SET OPTIONS (description="HRSA Health Professional Shortage Area primary-care score (integer 0-26; higher = more severe shortage)."),
  ALTER COLUMN is_statutory_safety_net_clinic SET OPTIONS (description="TRUE for FQHCs, RHCs, and CAHs (54 of 90 MS facilities). Used to compute nearest_safety_net_km and Community Telehealth Kiosk eligibility."),
  ALTER COLUMN latitude SET OPTIONS (description="Facility latitude in WGS84 degrees."),
  ALTER COLUMN longitude SET OPTIONS (description="Facility longitude in WGS84 degrees."),
  ALTER COLUMN data_provenance SET OPTIONS (description="Provenance tag documenting empirical CMS NPPES Type-2 + HRSA HPSA origin."),
  ALTER COLUMN facility_geom SET OPTIONS (description="Native BigQuery GEOGRAPHY point of the active facility (WGS84) for ST_DISTANCE spatial joins.");

-- 5. historical_facility_closures_10yr (13 columns)
ALTER TABLE `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.historical_facility_closures_10yr`
  ALTER COLUMN closure_event_id SET OPTIONS (description="Primary key identifying the documented 10-year facility closure event (2016-2023)."),
  ALTER COLUMN npi SET OPTIONS (description="Deactivated 10-digit CMS Type-2 organizational NPI when available (nullable STRING)."),
  ALTER COLUMN state_code SET OPTIONS (description="Two-letter USPS state postal code ('MS')."),
  ALTER COLUMN county_name SET OPTIONS (description="County or catchment area of the closed hospital/clinic."),
  ALTER COLUMN city SET OPTIONS (description="City where the closed facility operated."),
  ALTER COLUMN facility_name SET OPTIONS (description="Name of the closed hospital or organizational clinic."),
  ALTER COLUMN prior_facility_type SET OPTIONS (description="Facility classification prior to closure (e.g., CAH, FQHC)."),
  ALTER COLUMN closure_year SET OPTIONS (description="Calendar year of documented closure or CMS NPI deactivation (2016-2023)."),
  ALTER COLUMN closure_reason_or_status SET OPTIONS (description="Documented closure status or deactivation reason from UNC Sheps Center / CMS records."),
  ALTER COLUMN latitude SET OPTIONS (description="Closed facility latitude in WGS84 degrees."),
  ALTER COLUMN longitude SET OPTIONS (description="Closed facility longitude in WGS84 degrees."),
  ALTER COLUMN data_provenance SET OPTIONS (description="Provenance tag documenting UNC Cecil G. Sheps Center & CMS NPPES origin."),
  ALTER COLUMN closure_geom SET OPTIONS (description="Native BigQuery GEOGRAPHY point of the closed facility (WGS84) for ST_DISTANCE closure-impact calculations.");
