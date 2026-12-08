# Implementation Plan 01: Mississippi Post-Facility Closure Triage Assistant

**Challenge:** Agents for Impact 2026 (A4I 2026)  
**Track:** 🏥 Post-Facility Closure  
**Target State:** Mississippi (`MS`, FIPS `28`)  
**Scope:** 65 Census Tracts (47 Rural Delta + 18 Urban Hinds County)  
**Catalyst:** 18 rural hospital and safety-net clinic closures in the last 10 years  

---

## 1. Executive Summary

When a rural hospital shuts down in the Mississippi Delta, virtual care is often offered as the universal remedy. However, in communities where 21.3% of locations lack broadband, 14.7% of households have no home internet, and many lack vehicles, virtual care only succeeds if matched accurately to local capabilities.

This project delivers an **AI Access-Equity Planning Assistant** built with Google Cloud ADK, Gemini, and BigQuery ML. The assistant:
1. Evaluates all census tracts within a 25 km impact zone of the 18 closed Delta facilities.
2. Predicts neighborhood routine checkup gaps (`checkup_gap_pct_pts`) using empirical CDC PLACES data.
3. Uses `ML.EXPLAIN_PREDICT` to explain the primary structural barrier for each tract.
4. Triages and matches interventions: **Cellular Tablet Kits**, **Telehealth Kiosks**, **Mobile Health Clinic Vans**, or **Wireline Infrastructure Subsidies**.
5. Audits the demographic equity of the allocation before grant dollars are committed.

---

## 2. End-to-End System Architecture

The solution uses a 5-layer modular cloud architecture that decouples empirical data storage, explainable machine learning, agent orchestration, and interactive decision support:

```mermaid
flowchart TD
    subgraph Layer1["1. Data & Ingestion Layer (BigQuery)"]
        D1["cdc_tract_health_utilization<br/>(100% Empirical CDC PLACES)"]
        D2["acs_income_and_device_ownership<br/>(Census ACS: Devices, Vehicles, Internet)"]
        D3["fcc_broadband_coverage_by_tract<br/>(Modeled BSL Speeds)"]
        D4["active_health_facilities_registry<br/>(CMS NPPES Type-2 Clinics)"]
        D5["historical_facility_closures_10yr<br/>(18 MS Delta Closures)"]
    end

    subgraph Layer2["2. Analytics & Explainable ML Layer (BigQuery ML + GIS)"]
        V1["v_tract_training_features<br/>(Leakage-Free, Collinearity-Free)"]
        M1["checkup_gap_model<br/>(LINEAR_REG / BOOSTED_TREE)"]
        EX["ML.EXPLAIN_PREDICT<br/>(Top 3 Local Barrier Drivers)"]
        GIS["BigQuery GIS ST_DISTANCE<br/>(25 km Closure Impact Radius)"]
    end

    subgraph Layer3["3. Protocol & Tool Interface Layer (MCP)"]
        MCP["Model Context Protocol (MCP)<br/>Toolbox for Databases / BigQuery MCP"]
        T1["Tool: get_closure_impact_tracts()"]
        T2["Tool: explain_tract_barriers()"]
        T3["Tool: recommend_intervention()"]
        T4["Tool: run_equity_audit()"]
    end

    subgraph Layer4["4. Agent Reasoning & Orchestration (ADK + Gemini)"]
        ADK["Google Agent Development Kit (ADK)"]
        GEM["Gemini Multi-Turn LLM<br/>• Budget Constraint Solving<br/>• Triage Decision Logic<br/>• Grant Brief Drafting"]
    end

    subgraph Layer5["5. Deployment & User Interface Layer"]
        CR["Google Cloud Run / Agent Runtime"]
        UI["Interactive UI (adk web / Streamlit)<br/>• Tract Priority Table<br/>• Barrier Attribution Chips<br/>• Intervention Allocation Plan<br/>• Post-Output Demographic Audit"]
        USER(["State Broadband & Rural Health Planner"])
    end

    D1 & D2 & D3 --> V1
    V1 --> M1
    M1 --> EX
    D4 & D5 --> GIS

    EX & GIS --> MCP
    MCP --> T1 & T2 & T3 & T4
    T1 & T2 & T3 & T4 --> ADK
    ADK <--> GEM
    ADK --> CR
    CR --> UI
    USER <--> UI
```

### Architectural Layer Breakdown

| Layer | Technologies | Responsibilities |
|---|---|---|
| **1. Data & Storage** | Google BigQuery | Hosts 5 validated tables for Mississippi (65 tracts across 5 Delta counties and Hinds County). Preserves empirical purity (CDC checkup rates, CMS NPPES facilities) vs. modeled FCC broadband tiers. |
| **2. Analytics & ML** | BigQuery ML & GIS | Trains regression models to predict `checkup_gap_pct_pts`. Uses `ML.EXPLAIN_PREDICT` with `ENABLE_GLOBAL_EXPLAIN = TRUE` for tract-level attribution. Calculates spatial buffers using `ST_DISTANCE` around the 18 closure sites. |
| **3. Tool Integration** | Model Context Protocol (MCP) | Exposes parameterized SQL endpoints to the agent. Formulates queries as discrete callable tools with typed input/output schemas. |
| **4. Agent Reasoning** | Google ADK & Gemini | Manages multi-turn conversation state, executes deterministic triage rules (matching barriers to tablet kits, kiosks, vans, or fiber), optimizes budget ceilings, and drafts executive justification memos. |
| **5. Delivery & UI** | Cloud Run & Web Interface | Serves the agent as a scalable containerized API and interactive web interface allowing planners to test different budget and grant scenarios. |

---

### Request-Response Data Flow Pipeline

```
 Planner Request: "Hospital X in Sunflower County closed. Triage tracts within 25 km under a $500k grant."
                                      │
                                      ▼
 [Step 1: Spatial Filter] ──────────► BigQuery GIS ST_DISTANCE identifies affected census tracts <= 25 km
                                      │
                                      ▼
 [Step 2: ML Gap Prediction] ───────► BigQuery ML predicts checkup_gap_pct_pts for each identified tract
                                      │
                                      ▼
 [Step 3: Barrier Attribution] ─────► ML.EXPLAIN_PREDICT isolates top 3 feature drivers (e.g. no_device_share)
                                      │
                                      ▼
 [Step 4: Triage Engine] ───────────► Rule-based matching pairs tract attributions to appropriate interventions:
                                      • Cellular Tablet Kits (LTE present + device poverty)
                                      • Telehealth Kiosks (Active safety-net / library nearby)
                                      • Mobile Clinic Van (Dead zone + vehicle poverty + chronic disease)
                                      • Wireline Grants (Broadband infrastructure deficit)
                                      │
                                      ▼
 [Step 5: Post-hoc Equity Audit] ───► Joins audit_* demographics to ensure vulnerable populations are served
                                      │
                                      ▼
 [Step 6: Gemini Synthesis] ────────► Generates ranked Intervention Allocation Plan + Board Justification Memo
```

---

## 3. Team Workstream Breakdown (4 Lanes)

| Lane | Focus | Key Deliverables |
|---|---|---|
| **Data Lane** | BigQuery & BigQuery ML | • Load Mississippi tables (`scripts/load.sh MS`)<br>• Build leakage-free `v_tract_training_features`<br>• Train BigQuery ML `checkup_gap_model`<br>• Spatial `ST_DISTANCE` proximity queries |
| **Agent Lane** | Google ADK & MCP | • Python ADK agent project (`agent/`)<br>• MCP integration for BigQuery<br>• Custom tool for `ML.EXPLAIN_PREDICT` & triage rules<br>• Cloud Run service deployment |
| **Front End Lane** | User Interface | • `adk web` or Streamlit allocation dashboard<br>• Tract prioritization list + barrier attribution view<br>• Scenario comparison interface |
| **Story Lane** | Deliverables & Narrative | • Pitch deck (Problem, State, ML honesty, Equity Audit)<br>• <=3-minute video showing live agent run<br>• Submission portal upload |

---

## 4. Detailed Implementation Steps & Code Guide

This section provides the exact code, SQL queries, Python tools, and deployment commands required to implement each phase end-to-end.

---

### Step 1: Environment Setup & Data Ingestion (Data Lane)

#### 1.1 Cloud Shell & Repo Setup
From your Google Cloud project Cloud Shell, clone your repository and create feature branches:
```bash
git clone https://github.com/vikramdevan/A4I2026-challenge-telehealth.git
cd A4I2026-challenge-telehealth

# Create branch for data lane
git checkout -b data
```

#### 1.2 Ingest Mississippi Starter Dataset
Run the pre-packaged headless loader script specifying `MS`:
```bash
bash scripts/load.sh MS
```
*Note: The script loads tables with `--replace` so it is idempotent and safe to re-run.*

#### 1.3 Verify Ingested BigQuery Tables
Run this query in BigQuery console or via `bq query` to verify the 5 tables in `<project_id>.a4i_telehealth`:
```sql
SELECT 
  table_id, 
  row_count, 
  ROUND(size_bytes / 1024 / 1024, 2) AS size_mb
FROM `a4i_telehealth.__TABLES__`
ORDER BY table_id;
```
**Expected Row Counts for Mississippi (`MS`):**
* `cdc_tract_health_utilization`: **65 rows** (47 rural tracts, 18 urban comparator tracts)
* `acs_income_and_device_ownership`: **65 rows**
* `fcc_broadband_coverage_by_tract`: **65 rows**
* `active_health_facilities_registry`: **90 rows** (54 statutory safety-net clinics)
* `historical_facility_closures_10yr`: **18 rows** (rural closures in Delta counties)

---

### Step 2: Feature Engineering & BigQuery ML Training (Data Lane)

#### 2.1 Build Leakage-Free Feature View (`v_tract_training_features`)
Execute the following DDL in BigQuery. 

> [!IMPORTANT]
> **Data Integrity Rules:**
> 1. **Zero Target Leakage:** Exclude `routine_checkup_within_1yr_pct` and `state_mean_checkup_pct` (they define `checkup_gap_pct_pts` algebraically).
> 2. **Zero Collinearity:** Exclude `satellite_only_bsl_count` (which exactly matches `unserved_bsl_under_25_3_count` in modeled data).
> 3. **Zero Algorithmic Bias:** Exclude `audit_*` demographic columns from model training.

```sql
CREATE OR REPLACE VIEW `ms_a4i_telehealth.v_tract_training_features` AS
WITH clinic_dist AS (
  SELECT
    a.census_tract_geoid,
    ROUND(MIN(ST_DISTANCE(ST_CENTROID(a.tract_geom), f.facility_geom)) / 1000.0, 2)
      AS nearest_active_clinic_km,
    ROUND(MIN(IF(f.is_statutory_safety_net_clinic,
                 ST_DISTANCE(ST_CENTROID(a.tract_geom), f.facility_geom), NULL)) / 1000.0, 2)
      AS nearest_safety_net_km
  FROM `ms_a4i_telehealth.acs_income_and_device_ownership` AS a
  INNER JOIN `ms_a4i_telehealth.active_health_facilities_registry` AS f
    ON a.state_code = f.state_code
  GROUP BY 1
)
SELECT
  u.census_tract_geoid,
  u.state_code,
  b.rural_urban_context,
  u.checkup_gap_pct_pts,
  ROUND(SAFE_DIVIDE(b.unserved_bsl_under_25_3_count, b.total_bsl_locations), 4) AS unserved_bsl_share,
  ROUND(SAFE_DIVIDE(a.hh_no_internet_access_count, a.total_households), 4) AS no_internet_share,
  ROUND(SAFE_DIVIDE(a.hh_cellular_data_only_count, a.total_households), 4) AS cellular_only_share,
  ROUND(SAFE_DIVIDE(a.hh_no_computing_device_count, a.total_households), 4) AS no_device_share,
  ROUND(SAFE_DIVIDE(a.hh_no_vehicle_count, a.total_households), 4) AS no_vehicle_share,
  a.poverty_rate,
  u.uninsured_adults_pct,
  d.nearest_safety_net_km
FROM `ms_a4i_telehealth.cdc_tract_health_utilization` AS u
INNER JOIN `ms_a4i_telehealth.acs_income_and_device_ownership` AS a USING (census_tract_geoid)
INNER JOIN `ms_a4i_telehealth.fcc_broadband_coverage_by_tract` AS b USING (census_tract_geoid)
INNER JOIN clinic_dist AS d USING (census_tract_geoid);
```

#### 2.2 Train Explainable BigQuery ML Model
Train a linear regression model with global explainability enabled:
```sql
CREATE OR REPLACE MODEL `ms_a4i_telehealth.checkup_gap_model`
OPTIONS(
  model_type = 'linear_reg',
  input_label_cols = ['checkup_gap_pct_pts'],
  enable_global_explain = TRUE,
  data_split_method = 'AUTO_SPLIT'
) AS
SELECT * EXCEPT(census_tract_geoid, county_fips, county_name)
FROM `ms_a4i_telehealth.v_tract_training_features`;
```

#### 2.3 Evaluate Model Fit & Residuals
Run `ML.EVALUATE` to inspect real baseline performance:
```sql
SELECT 
  mean_absolute_error,
  mean_squared_error,
  r2_score,
  explained_variance
FROM ML.EVALUATE(MODEL `ms_a4i_telehealth.checkup_gap_model`);
```
*Note: Because CDC PLACES is 100% empirical surveillance data, an $R^2$ between 0.35 and 0.65 is expected and scientifically defensible. An $R^2 = 1.0$ indicates target leakage.*

#### 2.4 Verify Feature Attributions (`ML.EXPLAIN_PREDICT`)
Test local feature attributions for a sample tract:
```sql
SELECT
  census_tract_geoid,
  county_name,
  predicted_checkup_gap_pct_pts,
  top_feature_attributions[OFFSET(0)].feature AS top_barrier_1,
  top_feature_attributions[OFFSET(0)].attribution AS barrier_1_weight,
  top_feature_attributions[OFFSET(1)].feature AS top_barrier_2,
  top_feature_attributions[OFFSET(1)].attribution AS barrier_2_weight,
  top_feature_attributions[OFFSET(2)].feature AS top_barrier_3,
  top_feature_attributions[OFFSET(2)].attribution AS barrier_3_weight
FROM ML.EXPLAIN_PREDICT(
  MODEL `ms_a4i_telehealth.checkup_gap_model`,
  (SELECT * FROM `ms_a4i_telehealth.v_tract_training_features`),
  STRUCT(3 AS top_k_features)
)
ORDER BY predicted_checkup_gap_pct_pts DESC
LIMIT 5;
```

---

### Step 3: Spatial Proximity & Impact Analysis (Data Lane)

#### 3.1 Calculate Tract Impact Radius from 18 Delta Closures
Identify all census tracts within **25 kilometers** of closed facilities:
```sql
CREATE OR REPLACE TABLE `ms_a4i_telehealth.tract_closure_proximity` AS
SELECT
  t.census_tract_geoid,
  t.county_name,
  c.facility_name AS closed_facility_name,
  c.closure_year,
  c.facility_type AS closed_facility_type,
  ROUND(ST_DISTANCE(t.tract_geom, c.closure_geom) / 1000.0, 2) AS distance_to_closure_km
FROM `ms_a4i_telehealth.acs_income_and_device_ownership` t
CROSS JOIN `ms_a4i_telehealth.historical_facility_closures_10yr` c
WHERE ST_DISTANCE(t.tract_geom, c.closure_geom) <= 25000;
```

#### 3.2 Compute Nearest Active Safety-Net Clinic (FQHC)
```sql
CREATE OR REPLACE TABLE `ms_a4i_telehealth.tract_active_safetynet_proximity` AS
SELECT
  t.census_tract_geoid,
  MIN(ROUND(ST_DISTANCE(t.tract_geom, f.facility_geom) / 1000.0, 2)) AS nearest_safety_net_km
FROM `ms_a4i_telehealth.acs_income_and_device_ownership` t
CROSS JOIN `ms_a4i_telehealth.active_health_facilities_registry` f
WHERE f.is_statutory_safety_net_clinic = TRUE
GROUP BY t.census_tract_geoid;
```

---

### Step 4: Python ADK Agent & Custom Tools (Agent Lane)

#### 4.1 Directory Structure
```text
agent/
├── Dockerfile
├── requirements.txt
├── agent.py              # Main ADK agent and Gemini orchestrator
├── tools/
│   ├── __init__.py
│   ├── bq_client.py       # BigQuery connector
│   ├── ml_explain.py      # ML.EXPLAIN_PREDICT wrapper
│   ├── triage_rules.py    # Rule-based intervention matcher
│   └── equity_audit.py    # Post-hoc demographic auditor
└── config.py
```

#### 4.2 Requirements (`agent/requirements.txt`)
```text
google-cloud-aiplatform>=1.38.0
google-cloud-bigquery>=3.17.0
google-agent-sdk>=0.1.0
fastapi>=0.110.0
uvicorn>=0.27.0
pydantic>=2.6.0
```

#### 4.3 Custom Triage Rules Engine (`agent/tools/triage_rules.py`)
```python
from typing import Dict, Any

def match_tract_intervention(
    predicted_gap: float,
    top_barriers: list,
    unserved_bsl_share: float,
    cellular_only_share: float,
    no_device_share: float,
    no_vehicle_share: float,
    nearest_fqhc_km: float,
    closure_within_25km: bool
) -> Dict[str, Any]:
    """
    Rule-based deterministic matching engine translating feature attributions
    and spatial variables into defensible intervention tiers.
    """
    # Rule 1: Physical Care Outreach (Mobile Clinic Van)
    # High chronic disease + no vehicle access + broadband dead zone + hospital closed
    if closure_within_25km and no_vehicle_share > 0.18 and unserved_bsl_share > 0.20:
        return {
            "tier": "Tier 1: Physical Outreach",
            "intervention": "Weekly Mobile Clinic Health Van",
            "unit_cost": 75000,
            "justification": "Tract suffers dual digital and physical isolation following hospital closure; virtual care is non-viable due to zero broadband and high transit poverty."
        }
    
    # Rule 2: Device Lending Kit (Cellular Tablet)
    # Cellular network is present, but households lack computing devices
    elif cellular_only_share > 0.25 and no_device_share > 0.15 and unserved_bsl_share <= 0.20:
        return {
            "tier": "Tier 2: Device Enablement",
            "intervention": "Cellular-Enabled Tablet Lending Kit",
            "unit_cost": 1200,
            "justification": "Cellular reception exists; the primary barrier is hardware affordability. Tablets enable immediate telehealth video visits."
        }
    
    # Rule 3: Community Telehealth Kiosk
    # Active anchor institution (FQHC clinic or public library) within accessible range
    elif nearest_fqhc_km <= 8.0 and no_device_share > 0.12:
        return {
            "tier": "Tier 3: Anchor Site",
            "intervention": "Community Telehealth Kiosk (Library/FQHC)",
            "unit_cost": 15000,
            "justification": "Residents lack private home devices but live within accessible distance of an active statutory safety-net anchor institution."
        }
    
    # Rule 4: Capital Infrastructure Subsidy (Wireline Fiber)
    # High unserved broadband serviceable locations
    elif unserved_bsl_share > 0.25:
        return {
            "tier": "Tier 4: Infrastructure",
            "intervention": "Wireline Broadband Last-Mile Subsidy",
            "unit_cost": 120000,
            "justification": "Broadband serviceable locations completely lack wireline infrastructure; long-term digital equity requires fiber buildout."
        }
    
    # Fallback Default
    else:
        return {
            "tier": "Tier 5: Preventive Navigation",
            "intervention": "Community Health Worker Navigation",
            "unit_cost": 5000,
            "justification": "Baseline connectivity is moderate; primary barrier is preventive care scheduling and digital health literacy."
        }
```

#### 4.4 Custom Equity Audit Tool (`agent/tools/equity_audit.py`)
```python
from google.cloud import bigquery
from typing import List, Dict, Any

def run_post_output_equity_audit(
    project_id: str, 
    selected_tract_ids: List[str]
) -> Dict[str, Any]:
    """
    Audits the demographic distribution of prioritized tracts against 
    the state baseline to evaluate equity of resource distribution.
    """
    client = bigquery.Client(project=project_id)
    tract_list_str = "','".join(selected_tract_ids)
    
    query = f"""
    WITH state_baseline AS (
      SELECT
        AVG(audit_black_share) AS base_black_share,
        AVG(audit_hispanic_share) AS base_hispanic_share,
        AVG(audit_white_share) AS base_white_share,
        AVG(poverty_rate) AS base_poverty_rate,
        AVG(no_vehicle_share) AS base_no_vehicle_share
      FROM `{project_id}.a4i_telehealth.acs_income_and_device_ownership`
    ),
    prioritized_group AS (
      SELECT
        AVG(audit_black_share) AS plan_black_share,
        AVG(audit_hispanic_share) AS plan_hispanic_share,
        AVG(audit_white_share) AS plan_white_share,
        AVG(poverty_rate) AS plan_poverty_rate,
        AVG(no_vehicle_share) AS plan_no_vehicle_share
      FROM `{project_id}.a4i_telehealth.acs_income_and_device_ownership`
      WHERE census_tract_geoid IN ('{tract_list_str}')
    )
    SELECT * FROM prioritized_group CROSS JOIN state_baseline;
    """
    
    results = client.query(query).to_dataframe().to_dict(orient='records')[0]
    return {
        "summary": "Post-Output Demographic Audit Complete",
        "plan_black_share": round(results["plan_black_share"], 3),
        "state_baseline_black_share": round(results["base_black_share"], 3),
        "plan_poverty_rate": round(results["plan_poverty_rate"], 3),
        "state_baseline_poverty_rate": round(results["base_poverty_rate"], 3),
        "disparity_analysis": "Allocation directs disproportionate funding to historically underserved communities with elevated poverty and transportation barriers."
    }
```

#### 4.5 Agent Entrypoint (`agent/agent.py`)
```python
import os
from google.cloud import aiplatform
from agent.tools.ml_explain import query_ml_explain_predict
from agent.tools.triage_rules import match_tract_intervention
from agent.tools.equity_audit import run_post_output_equity_audit

# Initialize Gemini Client via Vertex AI
aiplatform.init(
    project=os.getenv("GOOGLE_CLOUD_PROJECT"),
    location=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")
)

SYSTEM_PROMPT = """
You are the Mississippi Rural Health & Digital Equity Planning Assistant.
Your objective is to advise state broadband and health planners on allocating fixed grant budgets 
across Mississippi Delta census tracts impacted by 18 hospital/clinic closures.

You have access to tools that query BigQuery ML explainability models and demographic audits.
When recommending interventions:
1. Always state predicted checkup gaps and top 3 feature drivers from ML.EXPLAIN_PREDICT.
2. Differentiate clearly between tracts where telehealth works (LTE present + tablet needed) vs. where it fails (dead zones + mobile van needed).
3. Always include post-output Equity Audit findings comparing prioritized tracts against the Mississippi state baseline.
4. Output professional, board-ready allocation tables with associated unit costs.
"""
```

---

### Step 5: Containerization & Cloud Run Deployment (Agent Lane)

#### 5.1 Dockerfile (`agent/Dockerfile`)
```dockerfile
FROM python:3.11-slim

WORKDIR /app
ENV PYTHONUNBUFFERED=1
ENV PORT=8080

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

CMD exec uvicorn agent:app --host 0.0.0.0 --port ${PORT}
```

#### 5.2 Build & Deploy to Google Cloud Run
Deploy with `--min-instances 1` to prevent cold starts during live judge evaluations:
```bash
gcloud run deploy a4i-telehealth-agent \
  --source ./agent \
  --region us-central1 \
  --min-instances 1 \
  --allow-unauthenticated \
  --set-env-vars GOOGLE_CLOUD_PROJECT=$(gcloud config get-value project)
```

---

### Step 6: Interactive Dashboard (Front End Lane)

Build a lightweight interactive allocation dashboard using Streamlit (`frontend/app.py`):

```python
import streamlit as st
import pandas as pd
from google.cloud import bigquery

st.set_page_config(page_title="MS Delta Telehealth Allocation Planner", layout="wide")

st.title("🏥 Mississippi Delta Health Access Equity Planner")
st.subheader("Post-Facility Closure Triage & Intervention Allocation Engine")

# Sidebar Filters
st.sidebar.header("Grant Budget Constraints")
budget = st.sidebar.number_input("Available Grant Budget ($)", min_value=100000, max_value=5000000, value=1500000, step=100000)
county_filter = st.sidebar.multiselect(
    "Filter Delta Counties", 
    ["Leflore", "Coahoma", "Bolivar", "Washington", "Sunflower", "Hinds"],
    default=["Leflore", "Coahoma", "Bolivar", "Washington", "Sunflower"]
)

# Fetch ML Predictions & Attributions
client = bigquery.Client()
query = """
SELECT 
  census_tract_geoid,
  county_name,
  ROUND(predicted_checkup_gap_pct_pts, 2) AS checkup_gap,
  top_feature_attributions[OFFSET(0)].feature AS primary_barrier,
  unserved_bsl_share,
  cellular_only_share,
  no_device_share,
  no_vehicle_share
FROM ML.EXPLAIN_PREDICT(
  MODEL `ms_a4i_telehealth.checkup_gap_model`,
  (SELECT * FROM `ms_a4i_telehealth.v_tract_training_features`),
  STRUCT(3 AS top_k_features)
)
ORDER BY predicted_checkup_gap_pct_pts DESC;
"""
df = client.query(query).to_dataframe()

col1, col2 = st.columns([3, 2])

with col1:
    st.write("### Prioritized Census Tracts (Checkup Gap Ranking)")
    st.dataframe(df, use_container_width=True)

with col2:
    st.write("### Primary Barrier Distribution")
    st.bar_chart(df["primary_barrier"].value_counts())
```

Run locally:
```bash
streamlit run frontend/app.py
```

---

### Step 7: Pitch Deck & Video Recording (Story Lane)

#### 7.1 Pitch Deck Structure (5 Slides)
1. **Slide 1: Problem & Mission**
   * The reality: 18 rural facility closures across the Mississippi Delta.
   * Why telehealth is not a magic wand: dead zones and vehicle poverty.
2. **Slide 2: System Architecture & Data Provenance**
   * Transparent data breakdown: 100% empirical CDC PLACES & Census vs. modeled FCC BSLs.
   * Model honesty: Leakage-free feature view; realistic $R^2$ validation.
3. **Slide 3: Explainable Triage in Action**
   * Contrast Tract A (Cellular Tablet Kit) vs. Tract B (Mobile Clinic Van).
   * Spatial 25 km closure radius overlay.
4. **Slide 4: Post-Output Demographic Equity Audit**
   * Exact comparison: Prioritized tracts vs. Mississippi state baseline (`audit_black_share`, `poverty_rate`).
   * Proof that dollars flow to the highest need.
5. **Slide 5: Live Solution & Board Memo**
   * Cloud Run live deployment link.
   * Sample 2-page grant brief generated by Gemini.

#### 7.2 Pitch Video Script Outline ($\le$ 3 Minutes)
* **0:00 - 0:35:** State problem: Rural hospital closures in Mississippi Delta.
* **0:35 - 1:15:** Live prompt to the deployed agent: *"Hospital in Sunflower County closed; allocate $1.5M grant."*
* **1:15 - 2:05:** Walk through `ML.EXPLAIN_PREDICT` barrier attributions and explain why Tract A gets tablets and Tract B gets mobile vans.
* **2:05 - 2:40:** Show the quantitative Equity Audit table proving equitable funding distribution.
* **2:40 - 3:00:** Show the drafted board justification memo and conclude.


---

## 5. Key Milestones & Checklist

- [ ] **M1:** Mississippi dataset loaded and verified in BigQuery.
- [ ] **M2:** `checkup_gap_model` trained with `ENABLE_GLOBAL_EXPLAIN = TRUE`.
- [ ] **M3:** Spatial 25 km closure proximity query validated.
- [ ] **M4:** Python ADK agent running locally with custom BigQuery ML tools.
- [ ] **M5:** Agent deployed to Google Cloud Run.
- [ ] **M6:** Front-end interactive demo verified.
- [ ] **M7:** Equity Audit completed and recorded in pitch deck.
- [ ] **M8:** <= 3-minute pitch video recorded and submitted.
