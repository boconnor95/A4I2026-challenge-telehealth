# [Team Name] — Digital Connectivity & Telehealth Access Equity Planning Assistant

> **Agents for Impact 2026 (A4I 2026)**  
> **Challenge:** Digital Connectivity & Telehealth Access Equity ("The Offline Community")  
> **Target State:** [e.g., Mississippi (MS) / California (CA) / Alabama (AL) / Georgia (GA) / Texas (TX) / New York (NY)]  
> **Chosen Track:** [e.g., 🏥 Post-Facility Closure / 📶 Digital Equity Grant Cycle / 🚐 FQHC Operating Year]  

---

## 🔗 Submission Links

- **Pitch Video (≤ 3 minutes):** [Link to Video]
- **Pitch Deck (PDF / Slides):** [Link to Deck]
- **Live Deployed Agent (Cloud Run / Agent Runtime):** [https://your-agent-url.a.run.app]
- **Google Skills Project ID:** `[your-skills-project-id]`
- **GitHub Repository:** `[https://github.com/your-org/your-repo]`

---

## 👥 Team Members & Roles

| Member | Lane | Responsibilities |
|---|---|---|
| **[Name]** (Team Lead) | Coordination & Story | Architecture alignment, submission deliverables, pitch deck |
| **[Name]** | Data Lane | BigQuery ML modeling, leakage-free feature view, spatial GIS joins |
| **[Name]** | Agent Lane | Python ADK agent, BigQuery MCP integration, custom attribution tool |
| **[Name]** | Front-End Lane | UI interface, interactive tract allocation table/map |
| **[Name]** | Story & Audit | Equity audit analysis, provenance documentation, video walkthrough |

---

## 1. Executive Summary & Planning Scenario

### The Problem
When rural clinics or hospitals close, telehealth is frequently cited as the default replacement. However, virtual care completely fails in **"double-jeopardy offline deserts"**—neighborhoods lacking wireline broadband, cellular coverage, computing hardware, or personal vehicles. Misallocating fixed grant funding (e.g., distributing cellular tablets into network dead zones) leaves vulnerable populations stranded.

### Our Scenario
> *"We advise rural health and broadband allocation in **[State]**. Following **[Facility closure / upcoming grant cycle / FQHC annual review]**, our board must allocate **$[Budget]** across **[County Names]** between wireline subsidies, cellular tablet kits, community telehealth kiosks, and mobile clinic vans. Here is what our model predicts, why it predicts it, and how our agent optimizes intervention delivery."*

---

## 2. Solution Architecture

```
[ BigQuery Dataset: a4i_telehealth ]
  ├── cdc_tract_health_utilization (Empirical CDC PLACES)
  ├── acs_income_and_device_ownership (Empirical US Census ACS)
  ├── fcc_broadband_coverage_by_tract (Modeled FCC BDC Benchmarks)
  ├── active_health_facilities_registry (Empirical CMS NPPES Type-2 Clinics)
  └── historical_facility_closures_10yr (Empirical UNC Sheps / CMS Closures)
                     │
                     ▼
[ Leakage-Free Feature View: v_tract_training_features ]
  • Predicts: checkup_gap_pct_pts
  • Leakage exclusions: routine_checkup_within_1yr_pct, state_mean_checkup_pct
  • Collinearity exclusions: satellite_only_bsl_count
  • Bias exclusions: audit_* demographic shares
                     │
                     ▼
[ BigQuery ML: checkup_gap_model (LINEAR_REG / BOOSTED_TREE) ]
  • Explanations: ENABLE_GLOBAL_EXPLAIN = TRUE
  • Real-time Inference: ML.EXPLAIN_PREDICT
                     │
                     ▼
[ Python ADK Planning Agent (Gemini + MCP) ]
  ├── Google-Managed BigQuery MCP Server (Schema inspection & GIS queries)
  └── Custom Python Tool: predict_and_match_interventions()
        ├── Evaluates top_k barrier attributions per tract
        ├── Applies spatial proximity thresholds (nearest_safety_net_km, closures)
        └── Allocates concrete interventions under constraint logic
                     │
                     ▼
[ Output Artifact: Board-Ready Intervention Allocation Plan ]
  • Ranked tracts by predicted checkup shortfall
  • Plain-English barrier attribution rationale
  • Matched intervention assignment (Subsidies / Tablets / Kiosks / Vans)
  • Post-Output Equity Audit report & Executive grant memo
```

---

## 3. Data Discipline & Modeling Hygiene

### Provenance Honesty
- **Empirical CDC PLACES (`cdc_tract_health_utilization`):** 100% real annual routine checkup shortfall (`checkup_gap_pct_pts`), centered against state baseline.
- **Empirical US Census ACS (`acs_income_and_device_ownership`):** Real household internet subscription counts, device access, zero-vehicle rates, and poverty rates.
- **Modeled FCC BDC (`fcc_broadband_coverage_by_tract`):** Labeled `[Modeled]` Broadband Serviceable Location counts calibrated to FCC rural/urban speed-tier availability distributions.
- **Empirical Facility Registries (`active_health_facilities_registry`, `historical_facility_closures_10yr`):** CMS NPPES Type-2 organizational facilities only (zero individual clinicians) + UNC Sheps Center rural hospital closures.

### Leakage & Collinearity Controls
1. **Target Leakage Safeguard:** `routine_checkup_within_1yr_pct` and `state_mean_checkup_pct` are strictly excluded from feature queries. (Retaining them causes artificial $R^2 = 1.000$ algebraic leakage).
2. **Collinearity Safeguard:** Dropped `satellite_only_bsl_count` because it is an exact duplicate of `unserved_bsl_under_25_3_count` across all rows in the modeled FCC table.
3. **Algorithmic Fairness (Equity Audit Rule):** `audit_*` demographic shares (`audit_black_share`, `audit_hispanic_share`, etc.) are completely excluded from model inputs and only joined post-hoc to evaluate allocation equity.

---

## 4. BigQuery ML Model & Evaluation

### Model Configuration
```sql
CREATE OR REPLACE MODEL `a4i_telehealth.checkup_gap_model`
OPTIONS (
  model_type = 'LINEAR_REG',
  input_label_cols = ['checkup_gap_pct_pts'],
  enable_global_explain = TRUE
) AS
SELECT * EXCEPT (census_tract_geoid, state_code)
FROM `a4i_telehealth.v_tract_training_features`;
```

### Model Performance Metrics (`ML.EVALUATE`)
| Metric | Our Model Value | Honest Baseline Discussion |
|---|---|---|
| **$R^2$ Score** | `[e.g., 0.42]` | Real-world empirical public health data yields an imperfect, non-leaked fit well below 1.0. |
| **Mean Absolute Error (MAE)** | `[e.g., 1.15 pts]` | Average absolute percentage point deviation in predicted checkup gap. |
| **Root Mean Squared Error (RMSE)**| `[e.g., 1.58 pts]` | Residual spread across rural and urban comparator tracts. |

---

## 5. Intervention Matching Decision Matrix

Our custom ADK tool interprets `ML.EXPLAIN_PREDICT` attributions and spatial clinic metrics to assign one of four tiers:

| Intervention Tier | Triggering Feature Drivers | Spatial & Infrastructure Preconditions | Rationale |
|---|---|---|---|
| 🌐 **Wireline Subsidies** | Top attribution: `unserved_bsl_share` | High unserved BSL count (`<25/3 Mbps`) | Addresses physical last-mile fiber/cable deficit where telehealth cannot stream. |
| 📱 **Cellular Tablet Kits** | Top attribution: `no_device_share`, `cellular_only_share` | `unserved_bsl_share` is low (cellular signal exists) | Solves device poverty without wasting fiber capex where cellular data is available. |
| 🏥 **Community Telehealth Kiosk** | Top attribution: `poverty_rate`, `uninsured_adults_pct` | Sited within ≤ 5 km of an active FQHC / library | Provides a supported, connected environment for low-income residents near community anchors. |
| 🚐 **Mobile Health Clinic Van** | Top attribution: `nearest_safety_net_km`, `no_vehicle_share` | Double-jeopardy zone (closure nearby, no vehicles, high chronic disease) | Physical outreach required because virtual care cannot bridge care in complete offline deserts. |

---

## 6. Post-Output Equity Audit

To ensure funding does not systematically favor urban clusters or bypass historically underserved populations, our agent audits the prioritized census tracts against the broader state baseline:

| Demographic / Socioeconomic Metric | State Baseline Mean | Top-Priority Prioritized Tracts | Directional Impact |
|---|---|---|---|
| **Average Poverty Rate** | `[e.g., 19.4%]` | `[e.g., 31.2%]` | +11.8% higher economic need reached |
| **Zero-Vehicle Household Share** | `[e.g., 8.2%]` | `[e.g., 16.5%]` | Prioritizes transit-isolated communities |
| **Black Population Share (`audit_black_share`)** | `[e.g., 38.0%]` | `[e.g., 54.1%]` | Verifies equitable coverage across historically under-resourced tracts |
| **Hispanic Population Share (`audit_hispanic_share`)** | `[e.g., ...%]` | `[e.g., ...%]` | Assessed post-allocation |
| **Rural vs. Urban Distribution** | `[e.g., 72% Rural]` | `[e.g., 85% Rural]` | Balances rural isolation against urban comparator pockets |

---

## 7. How to Run & Reproduce

### 1. Data Loading (Cloud Shell)
```bash
# Clone the repository
git clone https://github.com/[your-team]/[your-repo].git
cd [your-repo]

# Load tables into BigQuery for your chosen state (default: MS)
bash scripts/load.sh MS
```

### 2. Train Feature View & BQML Model
Run the SQL definitions in Section 13 of `notebooks/c_telehealth_01_load_explore.ipynb` in BigQuery Studio or via the BQ CLI:
```bash
bq query --use_legacy_sql=false < sql/train_model.sql
```

### 3. Launch Agent Locally
```bash
cd agent
pip install -r requirements.txt
adk web
```

### 4. Deploy to Cloud Run
```bash
gcloud run deploy telehealth-equity-planner \
  --source . \
  --region us-central1 \
  --allow-unauthenticated \
  --set-env-vars GOOGLE_CLOUD_PROJECT=[PROJECT_ID],A4I_DATASET=a4i_telehealth
```
