CREATE OR REPLACE MODEL `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.checkup_gap_model`
OPTIONS (
  model_type = 'LINEAR_REG',
  l2_reg = 1.0,
  data_split_method = 'NO_SPLIT',
  enable_global_explain = TRUE,
  input_label_cols = ['checkup_gap_pct_pts']
) AS
SELECT
  checkup_gap_pct_pts,
  cellular_only_share,
  nearest_safety_net_km
FROM `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth.v_tract_training_features`
WHERE is_rural = 1.0;
