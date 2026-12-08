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

## 4. Step-by-Step Technical Roadmap

### Phase 1: Data Loading & Validation (Minutes 0 - 30)
1. Execute the loader script for Mississippi:
   ```bash
   bash scripts/load.sh MS
   ```
2. Verify 5 tables in `<project_id>.a4i_telehealth`:
   - `cdc_tract_health_utilization` (65 rows)
   - `acs_income_and_device_ownership` (65 rows)
   - `fcc_broadband_coverage_by_tract` (65 rows)
   - `active_health_facilities_registry` (90 rows)
   - `historical_facility_closures_10yr` (18 rows)

### Phase 2: Feature Engineering & BigQuery ML (Minutes 30 - 75)
1. **Create Feature View (`v_tract_training_features`):**
   - **Target:** `checkup_gap_pct_pts`
   - **Leakage Prevention:** Exclude `routine_checkup_within_1yr_pct` and `state_mean_checkup_pct`.
   - **Collinearity Fix:** Exclude `satellite_only_bsl_count` (collinear with `unserved_bsl_under_25_3_count`).
   - **Bias Guardrail:** Exclude `audit_*` demographic columns from model training.
2. **Train Model:**
   ```sql
   CREATE OR REPLACE MODEL `a4i_telehealth.checkup_gap_model`
   OPTIONS(
     model_type = 'linear_reg',
     input_label_cols = ['checkup_gap_pct_pts'],
     enable_global_explain = TRUE
   ) AS
   SELECT * FROM `a4i_telehealth.v_tract_training_features`;
   ```
3. **Evaluate:**
   - Execute `ML.EVALUATE` to document realistic baseline metrics.
   - Prepare `ML.EXPLAIN_PREDICT` query returning `top_k_features = 3`.

### Phase 3: Spatial GIS Proximity Layer (Minutes 75 - 105)
1. Identify all census tracts within **25 km** of any of the 18 closed facilities:
   ```sql
   SELECT
     t.census_tract_geoid,
     t.county_name,
     c.facility_name AS closed_facility,
     c.closure_year,
     ST_DISTANCE(t.tract_geom, c.closure_geom) / 1000.0 AS distance_km
   FROM `a4i_telehealth.acs_income_and_device_ownership` t
   CROSS JOIN `a4i_telehealth.historical_facility_closures_10yr` c
   WHERE ST_DISTANCE(t.tract_geom, c.closure_geom) <= 25000
   ORDER BY distance_km ASC;
   ```
2. Calculate distance to nearest active statutory safety-net clinic (`is_statutory_safety_net_clinic = TRUE`).

### Phase 4: Agent Triage Engine & Decision Logic (Minutes 105 - 165)
Implement the triage matching algorithm in Python ADK:

```
                          [Tract within Closure Zone]
                                       │
            ┌──────────────────────────┴──────────────────────────┐
            ▼                                                     ▼
 [Broadband / Cellular Dead Zone]                      [Connectivity Available]
            │                                                     │
 ┌──────────┴──────────┐                               ┌──────────┴──────────┐
 ▼                     ▼                               ▼                     ▼
High Unserved BSLs    High Vehicle Poverty +          LTE present, but      Active FQHC / Library
                      High Chronic Disease            High Device Poverty   within 5 km
 │                     │                               │                     │
 ▼                     ▼                               ▼                     ▼
Wireline Subsidy      Mobile Health Clinic Van        Cellular Tablet Kit   Telehealth Kiosk
(Capital Grant)       (Physical Provider Outreach)    (Lending Program)     (Community Anchor)
```

1. **`get_closure_impact_tracts(closure_id_or_county)`**: Returns affected tracts, predicted checkup gaps, and distances.
2. **`explain_tract_barriers(census_tract_geoid)`**: Returns top 3 attributions from `ML.EXPLAIN_PREDICT`.
3. **`recommend_intervention(census_tract_geoid, budget_constraints)`**: Assigns intervention tier based on decision rules.
4. **`run_equity_audit(selected_tracts)`**: Joins `audit_*` demographic columns to evaluate demographic fairness against Mississippi baseline.

### Phase 5: Cloud Run Deployment & User Experience (Minutes 165 - 210)
1. Deploy ADK agent container to **Google Cloud Run**.
2. Connect front-end interface (e.g. `adk web` or Streamlit app) displaying:
   - Interactive map / list of Mississippi Delta closure zones.
   - Per-tract barrier attribution chips.
   - Intervention allocation breakdown with cost estimates.

### Phase 6: Synthesis & Video Recording (Minutes 210 - 270)
1. Draft the 2-page grant board justification brief using Gemini.
2. Finalize pitch deck highlighting:
   - Data provenance (empirical CDC/ACS vs. modeled FCC).
   - Leakage prevention and `ML.EVALUATE` results.
   - Quantitative Equity Audit outcome.
3. Record <= 3-minute pitch video showing a live run of the deployed agent.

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
