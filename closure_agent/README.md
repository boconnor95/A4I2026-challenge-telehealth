# Closure Agent

Specialized **Google ADK Agent** focused on **Post-Facility Closure Triage** across the Mississippi Delta.

## Architecture & Focus
- **Target Geography:** 18 historical rural hospital/clinic closures across the Mississippi Delta (65 census tracts within 25 km buffer).
- **Core Strategy:** Differentiating tracts where video telehealth can absorb lost physical care from double-jeopardy offline deserts requiring physical mobile health vans.
- **BigQuery ML Integration:** Live execution of `ML.EXPLAIN_PREDICT` against `ms_a4i_telehealth.checkup_gap_model` to extract local barrier attributions.
- **Compliance:** 100% target-leakage-free, zero demographic variables in model training, post-hoc demographic equity audit.

## Agent Capabilities & Tools
1. `get_closure_impacted_tracts`: Runs 25 km GIS buffer from 18 historical Delta closures.
2. `explain_tract_barriers`: Runs BigQuery `ML.EXPLAIN_PREDICT` for tract-level barrier weights.
3. `recommend_intervention`: Matches tracts to Mobile Vans, Kiosks, Tablets, or Wireline.
4. `run_equity_audit`: Post-output disparity ratios against Mississippi baseline.
