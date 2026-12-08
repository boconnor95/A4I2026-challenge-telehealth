# Agent Context: BigQuery Schema (`ms_a4i_telehealth`)

This file provides canonical BigQuery schema, view, model, and guardrail context for any AI agent (ADK runtime agent, MCP Toolbox, or coding assistant) working in this repository.

## Project & Dataset

- **Google Cloud Project:** `qwiklabs-gcp-00-bf8ffd42eeb5`
- **BigQuery Dataset:** `ms_a4i_telehealth` (Mississippi only — `MS`, FIPS `28`)
- **Geographic Scope:** 65 census tracts (`47` rural Delta tracts in Leflore, Coahoma, Bolivar, Washington, and Sunflower counties + `18` urban comparator tracts in Hinds County)
- **Primary Join Key:** `census_tract_geoid` (11-character `STRING`; preserve leading zeros and never cast to `INT64`)

## Tables (6 Total)

| Table | Rows | Cols | Grain | Provenance | Key Columns & Purpose |
|---|---:|---:|---|---|---|
| `cdc_tract_health_utilization` | 65 | 13 | 1 row / tract | 100% Empirical (CDC PLACES) | ML target `checkup_gap_pct_pts` (`state_mean_checkup_pct - routine_checkup_within_1yr_pct`), `adults_18plus_count`, `uninsured_adults_pct`, `diabetes_pct`, `hypertension_pct`, `disability_pct`, `measurement_year`, `data_provenance`. |
| `acs_income_and_device_ownership` | 65 | 26 | 1 row / tract | Empirical (U.S. Census ACS) | `total_population`, `total_households`, `median_household_income`, `poverty_rate`, `no_vehicle_rate`, `assistance_rate`, household counts (`hh_wireline_broadband_count`, `hh_cellular_data_only_count`, `hh_no_internet_access_count`, `hh_no_computing_device_count`, `hh_no_vehicle_count`), `latitude`, `longitude`, `tract_geom`, and post-hoc `audit_*` demographic share columns. |
| `fcc_broadband_coverage_by_tract` | 65 | 14 | 1 row / tract | Modeled (FCC BDC & ACS) | `rural_urban_context`, `total_bsl_locations`, `unserved_bsl_under_25_3_count`, `underserved_bsl_25_3_to_100_20_count`, `fiber_bsl_count`, `cable_dsl_bsl_count`, `fixed_wireless_bsl_count`, `satellite_only_bsl_count`, `isp_provider_count`, `data_provenance`. |
| `active_health_facilities_registry` | 90 | 14 | 1 row / organization | Empirical (CMS NPPES Type-2 & HRSA) | `facility_npi`, `facility_name`, `facility_type`, `taxonomy_code`, `county_name`, `city`, `zip_code`, `hpsa_primary_care_score`, `is_statutory_safety_net_clinic` (54 safety-net clinics), `latitude`, `longitude`, `facility_geom`. |
| `historical_facility_closures_10yr` | 18 | 13 | 1 row / closure | Empirical (UNC Sheps Center & CMS) | `closure_event_id`, `npi`, `facility_name`, `prior_facility_type`, `closure_year`, `closure_reason_or_status`, `county_name`, `city`, `latitude`, `longitude`, `closure_geom`. |
| `tract_planning_mart` | 65 | 64 | 1 row / tract | Derived Materialized Mart | Serving table joining all 5 base tables with `checkup_gap_model` predictions (`predicted_checkup_gap_pct_pts`, `model_baseline_value`, `top_attributions`), computed shares (`unserved_bsl_share`, `underserved_bsl_share`, `no_internet_share`, `cellular_only_share`, `no_device_share`, `no_vehicle_share`), spatial distances (`nearest_safety_net_km`, `safety_net_within_5km`, `nearest_closure_km`, `closures_within_25km`, `within_25km_closure_zone`, `closures_within_40km`), `tract_geojson`, and `audit_*` shares. |

## Views (4 Total)

- `v_tract_training_features` (65 rows, 12 cols): Leakage-free, collinearity-free, race-free ML feature view (`checkup_gap_pct_pts` + 9 model features).
- `v_tract_features_keyed` (65 rows, 16 cols): Extends `v_tract_training_features` with `county_name`, `km_to_nearest_clinic`, `diabetes_pct`, and `hypertension_pct`.
- `v_tract_explain_predict` (65 rows, 7 cols): Wraps `ML.EXPLAIN_PREDICT` on `checkup_gap_model` (top 3 attributions) joined with `county_name`.
- `v_closure_impact_tracts` (1,170 rows, 11 cols): Pairwise `65 × 18` tract-to-closure `distance_km` and `within_25km_impact_zone` (`<= 25 km`).

## BigQuery ML Models (3 Total)

- `checkup_gap_model` *(Primary Production)*: `LINEAR_REG` (`AUTO_SPLIT`), 9 features from `v_tract_training_features`.
- `checkup_gap_baseline_linear`: `LINEAR_REG` (`NO_SPLIT`), same 9 features (full-sample linear benchmark).
- `checkup_gap_boosted_tree`: `BOOSTED_TREE_REGRESSOR` (`NO_SPLIT`), 12 features — **must** be queried against `tract_planning_mart` (requires `diabetes_pct`, `nearest_closure_km`, `underserved_bsl_share`).

## Non-Negotiable Guardrails

1. **Zero Target Leakage:** Never use `routine_checkup_within_1yr_pct` or `state_mean_checkup_pct` as training features (`checkup_gap_pct_pts` is their difference).
2. **Zero Collinearity:** Never include `satellite_only_bsl_count` alongside `unserved_bsl_under_25_3_count` (exact 1:1 duplicate in `fcc_broadband_coverage_by_tract`).
3. **Post-Hoc Equity Audit Only:** Exclude all `audit_*` columns (`audit_black_share`, `audit_hispanic_share`, `audit_asian_share`, `audit_indigenous_share`, `audit_white_share`) from ML training and triage; join them only after allocation to audit demographic reach.
4. **Dead-Zone Safety Rule:** Never recommend Cellular Tablet Kits in connectivity dead zones; route double-jeopardy tracts to Mobile Clinic Vans or Wireline Subsidies.

## Column-Level Data Dictionary & Units

- **Full Column Reference:** See [`docs/DATA_DICTIONARY.md`](docs/DATA_DICTIONARY.md) for every column name, BigQuery type, unit/scale, and provenance across all 5 base tables, `tract_planning_mart`, and the 4 views.
- **Native BigQuery Metadata:** Run [`sql/02_apply_column_descriptions.sql`](sql/02_apply_column_descriptions.sql) to attach column descriptions directly to the tables in `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth` (readable via `INFORMATION_SCHEMA.COLUMN_FIELD_PATHS` and BigQuery MCP).
- **Critical Scale Notes:**
  - `cdc_tract_health_utilization.*_pct` (`routine_checkup_within_1yr_pct`, `state_mean_checkup_pct`, `uninsured_adults_pct`, `diabetes_pct`, `hypertension_pct`, `disability_pct`) and ACS rates/shares are **0.0–1.0 proportions**, not `0–100`.
  - `checkup_gap_pct_pts` is in **percentage points** (`(state_mean_checkup_pct - routine_checkup_within_1yr_pct) * 100`; positive `> 0` = worse than state mean).
  - `tract_planning_mart.routine_checkup_pct` and `state_mean_checkup_pct` are scaled `0–100`.
  - `hpsa_primary_care_score` is an integer `0–26` (higher = more severe primary-care shortage).
  - `ST_DISTANCE(tract_geom, facility_geom)` returns **meters**; divide by `1000.0` for kilometers.
