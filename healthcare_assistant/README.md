# Healthcare Assistant

Comprehensive **Mississippi Rural Health & Digital Equity Planning Assistant** built with Google Cloud ADK, Gemini, and BigQuery ML.

## Overview
This service powers the state rural health director and broadband equity planning workflow:
1. **Explainable Triage (`/api/triage`):** Calls BigQuery `ML.EXPLAIN_PREDICT` on `checkup_gap_model` to extract local structural barrier weights (BSL deficits, cellular coverage, vehicle poverty, clinic proximity).
2. **Precision Matching:** Allocates state capital across 4 intervention tiers within defined budget caps ($1,000,000 baseline).
3. **Double-Jeopardy Safeguard:** Automatically assigns physical Mobile Clinic Vans rather than digital telehealth when tracts experience high vehicle poverty and clinic distance > 10 km.
4. **Post-Hoc Equity Audit:** Computes demographic disparity ratios (Black, Hispanic, White, Poverty, Vehicle access) against Mississippi statewide baselines without introducing racial features to model training.
5. **Spatial Impact Radius (`/api/impacted-tracts`):** GIS analysis around historical Delta closures.
