# BigQuery Data Dictionary — `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth`

Complete column-level reference for every table and view in the Mississippi (`MS`, FIPS `28`) dataset loaded by [`notebooks/c_telehealth_01_load_explore.ipynb`](../notebooks/c_telehealth_01_load_explore.ipynb) and materialized by [`sql/01_bqml_pipeline.sql`](../sql/01_bqml_pipeline.sql) / [`scripts/create_views_and_mart.py`](../scripts/create_views_and_mart.py).

> **Important Unit & Scale Warning for Agents**
> - In `cdc_tract_health_utilization`, `*_pct` columns (`routine_checkup_within_1yr_pct`, `state_mean_checkup_pct`, `uninsured_adults_pct`, `diabetes_pct`, `hypertension_pct`, `disability_pct`) are stored as **0.0–1.0 proportions** (e.g., `0.836` = `83.6%`), **not** `0–100`.
> - `checkup_gap_pct_pts` is stored in **percentage points** (`(state_mean_checkup_pct - routine_checkup_within_1yr_pct) * 100`). Positive (`> 0`) means the tract trails the Mississippi state mean (worse preventive-care utilization).
> - In `tract_planning_mart`, `routine_checkup_pct` and `state_mean_checkup_pct` are scaled to **0–100** (`* 100`), while shares (`unserved_bsl_share`, `no_internet_share`, `poverty_rate`, `uninsured_adults_pct`, `diabetes_pct`, `audit_*`) remain **0.0–1.0 proportions**.
> - All `GEOGRAPHY` columns (`tract_geom`, `facility_geom`, `closure_geom`) use WGS84 spherical geography; `ST_DISTANCE(...)` returns **meters** (divide by `1000.0` for kilometers).
> - `census_tract_geoid` (11 chars), `county_fips` (5 chars), `facility_npi` / `npi` (10 chars), and `zip_code` (5 chars) are **`STRING`** identifiers to preserve leading zeros.

---

## 1. Base Tables Loaded by `c_telehealth_01_load_explore.ipynb`

### 1.1 `cdc_tract_health_utilization` (65 rows, 13 columns)
- **Grain:** 1 row per census tract (`census_tract_geoid`).
- **Provenance:** 100% real empirical public data from CDC PLACES (`data.cdc.gov` dataset `cwsq-ngmh`, `measurement_year = 2023`).

| Column | BigQuery Type | Scale / Format | Meaning & Agent Usage |
|---|---|---|---|
| `census_tract_geoid` | `STRING` | 11-char FIPS (`28...`) | Primary key. 11-digit Census tract GEOID (state + county + tract). Join key across CDC, ACS, and FCC tables. |
| `state_code` | `STRING` | 2-letter (`'MS'`) | Two-letter USPS state postal code (`MS` for Mississippi). |
| `county_name` | `STRING` | Text | County name (e.g., `Leflore County`, `Hinds County`). |
| `measurement_year` | `INT64` | Year (`2023`) | CDC PLACES surveillance measurement year. |
| `adults_18plus_count` | `INT64` | Count | Estimated adult population aged 18+ residing in the census tract. |
| `routine_checkup_within_1yr_pct` | `FLOAT64` | Proportion `[0, 1]` | Share of adults 18+ who visited a doctor for a routine checkup within the past year (`CHECKUP`). **DO NOT use as an ML feature (target leakage).** |
| `state_mean_checkup_pct` | `FLOAT64` | Proportion `[0, 1]` | Mean `routine_checkup_within_1yr_pct` across all tracts in the state (`~0.836` for MS). **DO NOT use as an ML feature (target leakage).** |
| `checkup_gap_pct_pts` | `FLOAT64` | Percentage points | **ML Target Variable.** `(state_mean_checkup_pct - routine_checkup_within_1yr_pct) * 100`. Positive (`> 0`) = lower checkup rate than state average (larger preventive-care shortfall); negative (`< 0`) = above state average. |
| `uninsured_adults_pct` | `FLOAT64` | Proportion `[0, 1]` | Share of adults aged 18–64 without health insurance (`ACCESS2`). Used as an ML feature. |
| `diabetes_pct` | `FLOAT64` | Proportion `[0, 1]` | Share of adults 18+ diagnosed with diabetes (`DIABETES`). Used in `v_tract_features_keyed` and `checkup_gap_boosted_tree`. |
| `hypertension_pct` | `FLOAT64` | Proportion `[0, 1]` | Share of adults 18+ diagnosed with high blood pressure (`BPHIGH`). Exposed in `v_tract_features_keyed` and `tract_planning_mart`. |
| `disability_pct` | `FLOAT64` | Proportion `[0, 1]` | Share of adults 18+ with any disability (`DISABILITY`). Exposed in `tract_planning_mart`. |
| `data_provenance` | `STRING` | Text | Source attribution tag documenting empirical CDC PLACES origin. |

---

### 1.2 `acs_income_and_device_ownership` (65 rows, 26 columns)
- **Grain:** 1 row per census tract (`census_tract_geoid`).
- **Provenance:** Real public data from US Census Bureau American Community Survey (ACS) 5-Year estimates + TIGER/Line polygons.

| Column | BigQuery Type | Scale / Format | Meaning & Agent Usage |
|---|---|---|---|
| `census_tract_geoid` | `STRING` | 11-char FIPS | Primary key and join key across tract-level tables. |
| `state_code` | `STRING` | 2-letter (`'MS'`) | Two-letter USPS state code. |
| `county_fips` | `STRING` | 5-char FIPS | 5-digit state+county FIPS code (stored as string to preserve leading zeros). |
| `county_name` | `STRING` | Text | County name. |
| `total_population` | `INT64` | Count | Total resident population of the census tract. |
| `total_households` | `INT64` | Count (`> 0`) | Total occupied households; denominator for computing `no_internet_share`, `cellular_only_share`, `no_device_share`, and `no_vehicle_share`. |
| `median_household_income` | `FLOAT64` | USD | Estimated median annual household income in dollars. |
| `population_below_poverty_count` | `INT64` | Count | Residents living below the federal poverty level. |
| `poverty_status_denom_count` | `INT64` | Count | Population for whom poverty status is determined (denominator for `poverty_rate`). |
| `hh_wireline_broadband_count` | `INT64` | Count | Households with a fixed wireline broadband subscription (cable, fiber, or DSL). |
| `hh_cellular_data_only_count` | `INT64` | Count | Households relying exclusively on a cellular/smartphone data plan with no home wireline internet. Divide by `total_households` for `cellular_only_share`. |
| `hh_no_internet_access_count` | `INT64` | Count | Households with no internet subscription of any kind at home. Divide by `total_households` for `no_internet_share`. |
| `hh_no_computing_device_count` | `INT64` | Count | Households with no desktop, laptop, tablet, or smartphone. Divide by `total_households` for `no_device_share`. |
| `hh_no_vehicle_count` | `INT64` | Count | Households with zero vehicles available. Divide by `total_households` for `no_vehicle_share`. |
| `poverty_rate` | `FLOAT64` | Proportion `[0, 1]` | Share of population below the federal poverty level. Used as an ML feature. |
| `no_vehicle_rate` | `FLOAT64` | Proportion `[0, 1]` | Precomputed share of households with no vehicle available. Critical for identifying physical transportation deserts after facility closures. |
| `assistance_rate` | `FLOAT64` | Proportion `[0, 1]` | Share of households receiving public assistance / SNAP benefits. |
| `audit_black_share` | `FLOAT64` | Proportion `[0, 1]` | Share of tract population identifying as Black / African American. **POST-HOC EQUITY AUDIT ONLY — exclude from ML training.** |
| `audit_hispanic_share` | `FLOAT64` | Proportion `[0, 1]` | Share of tract population identifying as Hispanic or Latino. **POST-HOC EQUITY AUDIT ONLY — exclude from ML training.** |
| `audit_asian_share` | `FLOAT64` | Proportion `[0, 1]` | Share of tract population identifying as Asian. **POST-HOC EQUITY AUDIT ONLY — exclude from ML training.** |
| `audit_indigenous_share` | `FLOAT64` | Proportion `[0, 1]` | Share of tract population identifying as American Indian / Alaska Native. **POST-HOC EQUITY AUDIT ONLY — exclude from ML training.** |
| `audit_white_share` | `FLOAT64` | Proportion `[0, 1]` | Share of tract population identifying as White (non-Hispanic). **POST-HOC EQUITY AUDIT ONLY — exclude from ML training.** |
| `latitude` | `FLOAT64` | Degrees (WGS84) | Tract centroid latitude. |
| `longitude` | `FLOAT64` | Degrees (WGS84) | Tract centroid longitude. |
| `data_provenance` | `STRING` | Text | Source attribution tag documenting US Census ACS 5-Year origin. |
| `tract_geom` | `GEOGRAPHY` | Polygon (WGS84) | Native BigQuery `GEOGRAPHY` polygon of the census tract boundary (loaded from GeoParquet WKB). Use `ST_CENTROID(tract_geom)` or `ST_DISTANCE(tract_geom, ...)`. |

---

### 1.3 `fcc_broadband_coverage_by_tract` (65 rows, 14 columns)
- **Grain:** 1 row per census tract (`census_tract_geoid`).
- **Provenance:** **`[Modeled]`** from FCC Broadband Data Collection (BDC) rural/urban speed-tier benchmarks calibrated to ACS baselines. Always disclose modeled provenance when citing these columns.

| Column | BigQuery Type | Scale / Format | Meaning & Agent Usage |
|---|---|---|---|
| `census_tract_geoid` | `STRING` | 11-char FIPS | Primary key and join key across tract-level tables. |
| `state_code` | `STRING` | 2-letter (`'MS'`) | Two-letter USPS state code. |
| `county_fips` | `STRING` | 5-char FIPS | 5-digit state+county FIPS code. |
| `county_name` | `STRING` | Text | County name. |
| `rural_urban_context` | `STRING` | `'Rural'` or `'Urban Comparator'` | Study stratum: `Rural` (47 MS Delta tracts) vs. `Urban Comparator` (18 Hinds County tracts). Used as a categorical ML feature. |
| `total_bsl_locations` | `INT64` | Count | Total modeled Broadband Serviceable Locations (BSLs) in the tract; denominator for `unserved_bsl_share` and `underserved_bsl_share`. |
| `unserved_bsl_under_25_3_count` | `INT64` | Count | BSLs lacking `25/3 Mbps` wireline broadband (cannot sustain reliable two-way HD video telehealth). Divide by `total_bsl_locations` for `unserved_bsl_share`. |
| `underserved_bsl_25_3_to_100_20_count` | `INT64` | Count | BSLs with `25/3 Mbps` to `<100/20 Mbps` service (struggles under multi-user household load). Divide by `total_bsl_locations` for `underserved_bsl_share`. |
| `fiber_bsl_count` | `INT64` | Count | BSLs with fiber-to-the-premises availability. |
| `cable_dsl_bsl_count` | `INT64` | Count | BSLs with cable or DSL wireline availability. |
| `fixed_wireless_bsl_count` | `INT64` | Count | BSLs with terrestrial fixed wireless availability. |
| `satellite_only_bsl_count` | `INT64` | Count | BSLs reachable only by satellite. **EXACT COLLINEARITY WARNING:** Identical to `unserved_bsl_under_25_3_count` on 65/65 rows — **exclude from BQML** to avoid splitting attributions. |
| `isp_provider_count` | `INT64` | Count | Count of distinct internet service providers operating in the tract (indicator of market competition). |
| `data_provenance` | `STRING` | Text | Provenance tag explicitly marking `[Modeled]` FCC BDC benchmark calibration. |

---

### 1.4 `active_health_facilities_registry` (90 rows, 14 columns)
- **Grain:** 1 row per active Type-2 organizational healthcare facility (`facility_npi`; zero individual clinicians).
- **Provenance:** Real public organizational records from CMS NPPES (`entity_type_code = 2`) enriched with HRSA HPSA primary-care shortage scores.

| Column | BigQuery Type | Scale / Format | Meaning & Agent Usage |
|---|---|---|---|
| `facility_npi` | `STRING` | 10-digit NPI | Primary key. Unique 10-digit CMS Type-2 organizational National Provider Identifier. |
| `state_code` | `STRING` | 2-letter (`'MS'`) | Two-letter USPS state code. |
| `county_name` | `STRING` | Text | County where the facility is located. |
| `city` | `STRING` | Text | City where the facility is located. |
| `zip_code` | `STRING` | 5-char ZIP | 5-digit postal ZIP code (string to preserve leading zeros). |
| `facility_name` | `STRING` | Text | Organization legal/operating name. |
| `taxonomy_code` | `STRING` | NUCC code | Self-reported CMS NPPES taxonomy code (e.g., `282NC0060X` = CAH). *Note:* In MS, `University Of Mississippi Medical Center` (Hinds County) self-reports `282NC0060X`. |
| `facility_type` | `STRING` | Category | Facility classification: `Critical Access Hospital (CAH)`, `Federally Qualified Health Center (FQHC)`, `General Acute Care Hospital`, `Outpatient Community Health Clinic`, or `Rural Health Clinic (RHC)`. |
| `hpsa_primary_care_score` | `INT64` | Integer `[0, 26]` | HRSA Health Professional Shortage Area primary-care score. Higher score = more severe provider shortage. |
| `is_statutory_safety_net_clinic` | `BOOL` | `TRUE` / `FALSE` | `TRUE` for FQHCs, RHCs, and CAHs (`54` of `90` MS facilities). Used to compute `nearest_safety_net_km` and qualify tracts for Community Telehealth Kiosks. |
| `latitude` | `FLOAT64` | Degrees (WGS84) | Facility latitude. |
| `longitude` | `FLOAT64` | Degrees (WGS84) | Facility longitude. |
| `data_provenance` | `STRING` | Text | Source attribution tag documenting CMS NPPES Type-2 + HRSA HPSA origin. |
| `facility_geom` | `GEOGRAPHY` | Point (WGS84) | Native BigQuery `GEOGRAPHY` point of the facility for `ST_DISTANCE` queries. |

---

### 1.5 `historical_facility_closures_10yr` (18 rows, 13 columns)
- **Grain:** 1 row per documented rural hospital or organizational clinic closure (`closure_event_id`, 2016–2023).
- **Provenance:** Real public organizational records from the UNC Cecil G. Sheps Center rural hospital closure tracker and deactivated CMS NPPES Type-2 NPIs.

| Column | BigQuery Type | Scale / Format | Meaning & Agent Usage |
|---|---|---|---|
| `closure_event_id` | `STRING` | ID (`CLS-MS-...` / `NPI-DEACT-...`) | Primary key identifying the documented closure event. |
| `npi` | `STRING` | 10-digit NPI (nullable) | Deactivated CMS Type-2 organizational NPI when available. |
| `state_code` | `STRING` | 2-letter (`'MS'`) | Two-letter USPS state code. |
| `county_name` | `STRING` | Text | County or catchment where the closed facility operated. |
| `city` | `STRING` | Text | City where the closed facility operated. |
| `facility_name` | `STRING` | Text | Name of the closed hospital or clinic. |
| `prior_facility_type` | `STRING` | Category | Facility type prior to closure (e.g., `Critical Access Hospital (CAH)`, `Federally Qualified Health Center (FQHC)`). |
| `closure_year` | `INT64` | Year (`2016–2023`) | Calendar year of documented closure or NPI deactivation. |
| `closure_reason_or_status` | `STRING` | Text | Closure status or deactivation reason from Sheps Center / CMS records. |
| `latitude` | `FLOAT64` | Degrees (WGS84) | Closed facility latitude. |
| `longitude` | `FLOAT64` | Degrees (WGS84) | Closed facility longitude. |
| `data_provenance` | `STRING` | Text | Source attribution tag documenting UNC Sheps Center / CMS NPPES origin. |
| `closure_geom` | `GEOGRAPHY` | Point (WGS84) | Native BigQuery `GEOGRAPHY` point used to measure `nearest_closure_km` and the 25 km impact zone. |

---

## 2. Derived Serving Table & Analytical Views

### 2.1 `v_tract_training_features` (65 rows, 12 columns)
Leakage-free, collinearity-free, race-free ML training view feeding `checkup_gap_model` and `checkup_gap_baseline_linear`.
- **Identifiers:** `census_tract_geoid`, `state_code` (excluded from `CREATE MODEL` via `EXCEPT`).
- **Target:** `checkup_gap_pct_pts` (percentage points, `+` = worse).
- **9 Model Features:**
  - `rural_urban_context` (`STRING`): `'Rural'` vs. `'Urban Comparator'`.
  - `unserved_bsl_share` (`FLOAT64`, `[0, 1]`): `SAFE_DIVIDE(unserved_bsl_under_25_3_count, total_bsl_locations)`.
  - `no_internet_share` (`FLOAT64`, `[0, 1]`): `SAFE_DIVIDE(hh_no_internet_access_count, total_households)`.
  - `cellular_only_share` (`FLOAT64`, `[0, 1]`): `SAFE_DIVIDE(hh_cellular_data_only_count, total_households)`.
  - `no_device_share` (`FLOAT64`, `[0, 1]`): `SAFE_DIVIDE(hh_no_computing_device_count, total_households)`.
  - `no_vehicle_share` (`FLOAT64`, `[0, 1]`): `SAFE_DIVIDE(hh_no_vehicle_count, total_households)`.
  - `poverty_rate` (`FLOAT64`, `[0, 1]`): ACS tract poverty proportion.
  - `uninsured_adults_pct` (`FLOAT64`, `[0, 1]`): CDC PLACES uninsured adult proportion.
  - `nearest_safety_net_km` (`FLOAT64`, km): Distance from `ST_CENTROID(tract_geom)` to the closest active facility where `is_statutory_safety_net_clinic = TRUE`.

### 2.2 `v_tract_features_keyed` (65 rows, 16 columns)
Extends `v_tract_training_features` with `county_name`, `km_to_nearest_clinic` (distance in km to any active facility, safety-net or not), `diabetes_pct`, and `hypertension_pct`.

### 2.3 `v_tract_explain_predict` (65 rows, 7 columns)
Wraps `ML.EXPLAIN_PREDICT` on `checkup_gap_model` (`top_k_features = 3`):
- `census_tract_geoid`, `county_name`, `rural_urban_context`
- `actual_checkup_gap_pct_pts` (`FLOAT64`, pct pts): Observed CDC PLACES checkup gap.
- `predicted_checkup_gap_pct_pts` (`FLOAT64`, pct pts): Model-predicted checkup gap (`> 0` = higher need).
- `baseline_prediction_value` (`FLOAT64`, pct pts): Model intercept/baseline before local feature attributions.
- `top_feature_attributions` (`ARRAY<STRUCT<feature STRING, attribution FLOAT64>>`): Top 3 additive local feature contributions in percentage points.

### 2.4 `v_closure_impact_tracts` (1,170 rows, 11 columns)
Pairwise cross-join (`65 tracts × 18 closures`): `census_tract_geoid`, `county_name`, `rural_urban_context`, `closure_event_id`, `closed_facility`, `prior_facility_type`, `closed_facility_city`, `closed_facility_county`, `closure_year`, `distance_km` (`ST_DISTANCE(tract_geom, closure_geom) / 1000.0`), `within_25km_impact_zone` (`BOOL`, `<= 25 km`).

### 2.5 `tract_planning_mart` (65 rows, 64 columns)
Materialized serving table consolidating all 5 base tables, `checkup_gap_model` predictions (`predicted_checkup_gap_pct_pts`, `model_baseline_value`, `top_attributions` with top 5 features), computed shares (`unserved_bsl_share`, `underserved_bsl_share`, `no_internet_share`, `cellular_only_share`, `no_device_share`, `no_vehicle_share`), spatial nearest-facility and nearest-closure metadata (`safety_net_within_5km`, `nearest_active_clinic_*`, `nearest_safety_net_*`, `nearest_closure_*`, `closures_within_25km`, `within_25km_closure_zone`, `closures_within_40km`), GeoJSON (`tract_geojson`), provenance (`cdc_provenance`, `acs_provenance`, `fcc_provenance`), and post-hoc `audit_*` demographic shares. **Required input table for `checkup_gap_boosted_tree`** (supplies `diabetes_pct`, `nearest_closure_km`, `underserved_bsl_share`).
