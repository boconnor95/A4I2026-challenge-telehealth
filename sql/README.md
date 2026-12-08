# BigQuery Telehealth SQL Deployment & Restore Guide

Dataset: `qwiklabs-gcp-00-bf8ffd42eeb5.ms_a4i_telehealth`

## Run Order (Promote / Deploy)

Run each SQL file individually in order (stop on any error):

1. `v_tract_training_features.sql` — Rebuilds the clean feature view (65 tracts, centroid distance to safety-net clinics, plus `is_rural`).
2. `checkup_gap_model.sql` — Trains `checkup_gap_model` (`LINEAR_REG`, `l2_reg = 1.0`, `NO_SPLIT`, `enable_global_explain = TRUE`) on rural tracts (`is_rural = 1.0`) using only `cellular_only_share` and `nearest_safety_net_km`.
3. `v_tract_explain_predict.sql` — Computes `ML.EXPLAIN_PREDICT` on rural rows and `LEFT JOIN`s onto all 65 tracts (NULLing model columns for `Hinds County`).
4. `v_closure_impact_tracts.sql` — Computes centroid-based distances to the 2 Delta-relevant closures (`CLS-MS-01`, `CLS-MS-02`).
5. `tract_planning_mart.sql` — Rebuilds `tract_planning_mart` from `tract_planning_mart_backup`, `v_tract_explain_predict`, and `v_closure_impact_tracts`, setting `eligible_for_funding = FALSE` for `Hinds County`.

Example CLI execution:
```bash
for f in v_tract_training_features.sql checkup_gap_model.sql v_tract_explain_predict.sql v_closure_impact_tracts.sql tract_planning_mart.sql; do
  bq query --use_legacy_sql=false --project_id=qwiklabs-gcp-00-bf8ffd42eeb5 < "sql/$f"
done
```

## Restore Commands (Rollback)

To roll back to the pre-promotion state using `sql/backup/` and BigQuery backups:

```bash
# 1. Restore base views and model from sql/backup/
bq query --use_legacy_sql=false --project_id=qwiklabs-gcp-00-bf8ffd42eeb5 < sql/backup/v_tract_training_features.sql
bq query --use_legacy_sql=false --project_id=qwiklabs-gcp-00-bf8ffd42eeb5 < sql/backup/v_closure_impact_tracts.sql
bq cp -f qwiklabs-gcp-00-bf8ffd42eeb5:ms_a4i_telehealth.checkup_gap_model_backup qwiklabs-gcp-00-bf8ffd42eeb5:ms_a4i_telehealth.checkup_gap_model
bq query --use_legacy_sql=false --project_id=qwiklabs-gcp-00-bf8ffd42eeb5 < sql/backup/v_tract_explain_predict.sql

# 2. Restore tract_planning_mart from tract_planning_mart_backup
bq cp -f qwiklabs-gcp-00-bf8ffd42eeb5:ms_a4i_telehealth.tract_planning_mart_backup qwiklabs-gcp-00-bf8ffd42eeb5:ms_a4i_telehealth.tract_planning_mart
```
