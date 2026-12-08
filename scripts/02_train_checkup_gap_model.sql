-- ==============================================================================
-- 02_train_checkup_gap_model.sql
-- Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity
-- Step B: Train Explainable Linear Regression Model in BigQuery ML
-- ==============================================================================
-- NOTES:
-- - Uses LINEAR_REG with ENABLE_GLOBAL_EXPLAIN = TRUE
-- - Drops non-feature identifiers (census_tract_geoid, state_code) from training
-- - Evaluates baseline fit via ML.EVALUATE (R^2 ~ 0.35-0.65 expected; R^2 = 1.0 indicates leakage)
-- ==============================================================================

-- 1. Train Model
CREATE OR REPLACE MODEL `a4i_telehealth.checkup_gap_model`
OPTIONS (
  model_type = 'LINEAR_REG',
  input_label_cols = ['checkup_gap_pct_pts'],
  enable_global_explain = TRUE
) AS
SELECT * EXCEPT (census_tract_geoid, state_code)
FROM `a4i_telehealth.v_tract_training_features`;

-- 2. Evaluate Model Fit & Residuals
-- If R^2 = 1.000, checkup columns leaked into the feature view!
SELECT 
  mean_absolute_error,
  mean_squared_error,
  r2_score,
  explained_variance
FROM ML.EVALUATE(MODEL `a4i_telehealth.checkup_gap_model`);

-- 3. Inspect Global Feature Weights (Positive weight = increases checkup gap)
SELECT
  processed_input,
  weight,
  standard_error
FROM ML.WEIGHTS(MODEL `a4i_telehealth.checkup_gap_model`)
ORDER BY ABS(weight) DESC;
