# Digital Connectivity & Telehealth Access Equity ("The Offline Community")

> **Agents for Impact 2026 (A4I 2026)** Challenge Summary & Reference Guide  
> **Source Repository:** [Bornism/A4I2026-challenge-telehealth](https://github.com/Bornism/A4I2026-challenge-telehealth)

---

## 1. Executive Summary & Problem Context

When a rural hospital or safety-net clinic closes its doors, policymakers and healthcare executives routinely promise that virtual care and telemedicine will fill the void. Across rural America, nearly two hundred hospitals have shut down or curtailed inpatient care over the past two decades.

In communities left behind, telemedicine only works if households have:
1. High-speed, low-latency broadband or cellular reception,
2. An internet-enabled computing device/screen, and
3. Transportation options when in-person follow-up care is required.

Without these foundational components, virtual care promises ring hollow. This challenge frames digital health equity as an **intervention-matching problem under a fixed budget**. 

Deploying fiber infrastructure, lending cellular-enabled tablets, installing telehealth kiosks in public libraries or FQHCs, and dispatching mobile clinic vans address four fundamentally distinct structural barriers:
- Subsidizing tablets in a broadband/cellular dead zone wastes resources on screens that cannot connect.
- Subsidizing fiber where affordability and hardware devices are the primary hurdles delays immediate patient care.
- Expecting virtual care to replace acute/chronic care for elderly patients without transportation creates severe care gaps.

The mission is to build an **autonomous AI-driven Access-Equity Planning Assistant** that forecasts neighborhood-level preventive checkup deficits, explains the specific local barriers driving those gaps, and recommends optimal, evidence-backed interventions before grant budgets are misallocated.

---

## 2. Core Pillars of the Solution

The solution revolves around four measurable concepts at the census-tract level:

| Pillar | Technical Definition | Role in System |
|---|---|---|
| **Checkup Gap (`checkup_gap_pct_pts`)** | Percentage points a census tract's annual routine checkup rate falls *below* its state baseline mean (`> 0` indicates worse utilization). | The primary **BigQuery ML** prediction target. |
| **Barrier Attribution** | Top local feature drivers pushing a tract's checkup shortfall up or down. | Computed using **BigQuery ML `ML.EXPLAIN_PREDICT`**. |
| **Spatial Proximity** | Geographic distance to active safety-net clinics and 10-year closed facilities. | Calculated via BigQuery GIS (`ST_DISTANCE`). |
| **Equity Audit (`audit_*`)** | Tract-level racial/ethnic and socioeconomic demographics. | **Deliberately excluded** from ML training to avoid bias; used post-hoc to audit allocation fairness. |

---

## 3. Intervention Matching Logic

Planners evaluate and match specific interventions based on tract-level feature attributions:

```
                                  [Census Tract Checkup Gap Identified]
                                                    │
                 ┌──────────────────────────────────┴──────────────────────────────────┐
                 ▼                                                                     ▼
    Is Wireline / Cellular Absent?                                         Is Connectivity Available?
                 │                                                                     │
        ┌────────┴────────┐                                                   ┌────────┴────────┐
        ▼                 ▼                                                   ▼                 ▼
[High Unserved BSLs]  [Extreme Transit & Care Isolation]             [LTE Present, No Device]  [Active Safety-Net Nearby]
        │                         │                                           │                         │
        ▼                         ▼                                           ▼                         ▼
  Wireline Subsidies       Mobile Health Clinic                        Cellular-Enabled Tablet    Telehealth Kiosk
 (Infrastructure Grant)      (On-site Physical Van)                      Lending Programs          (Library / FQHC Site)
```

1. **Wireline Infrastructure Subsidies:** Targeted at tracts with high unserved broadband serviceable locations (`unserved_bsl_share`).
2. **Cellular-Enabled Tablet Kits:** Best for tracts with mobile carrier coverage but high device poverty (`cellular_only_share` + `no_device_share`).
3. **Community Telehealth Kiosks:** Best for tracts near active community anchors (FQHCs, public libraries) with moderate transit accessibility.
4. **Mobile Clinic Vans:** Essential for tracts facing dual digital and physical isolation, high chronic disease prevalence (`diabetes_pct`, `hypertension_pct`), and zero nearby facilities.

---

## 4. Challenge Tracks

Teams align their agent workflow to one of three planning tracks:

| Track | Planning Trigger | Core Decision | Key Challenge |
|---|---|---|---|
| 🏥 **Post-Facility Closure** | A rural hospital or clinic has closed within the past 10 years (`historical_facility_closures_10yr`). | Triage surrounding tracts losing physical access. | Distinguishing tracts where telehealth can absorb demand from completely disconnected tracts needing mobile vans. |
| 📶 **Digital Equity Grant Cycle** | State digital-equity office allocating fixed grant subsidies. | Balance wireline infrastructure subsidies vs. cellular tablet kit distributions. | Preventing device distribution to network dead zones and avoiding capital-heavy fiber builds where device access is the true bottleneck. |
| 🚐 **FQHC Operating Year** | Regional safety-net network siting library telehealth kiosks vs. a weekly mobile health van. | Select fixed kiosk sites vs. mobile physical outreach. | Prioritizing aging rural tracts with high chronic disease burden (`diabetes_pct`) and transport deficits (`no_vehicle_share`). |

---

## 5. State Datasets & Selection Matrix

The starter dataset covers six states, each pairing **5 rural high-need counties** with **1 urban comparator county** (18 urban tracts):

| State | FIPS | Rural Counties (+ Urban Comparator) | Total Tracts (Rural + Urban) | Unserved BSLs (<25/3) | No Home Internet | Active Facilities (Safety-Net) | 10-Yr Closures |
|---|---|---|---:|---:|---:|---:|---:|
| **MS** *(Default)* | `28` | Leflore, Coahoma, Bolivar, Washington, Sunflower + *Hinds* | 65 (47 + 18) | 21.3% | 14.7% | 90 (54) | 18 |
| **AL** | `01` | Dallas, Wilcox, Perry, Lowndes, Sumter + *Jefferson* | 43 (25 + 18) | 15.6% | 10.4% | 89 (53) | 3 |
| **GA** | `13` | Dougherty, Terrell, Crisp, Ware, Emanuel + *Fulton* | 57 (39 + 18) | 20.6% | 12.9% | 90 (54) | 2 |
| **TX** | `48` | Hidalgo, Starr, Zavala, Cherokee, Nacogdoches + *Dallas* | 72 (54 + 18) | 19.0% | 11.0% | 90 (54) | 6 |
| **CA** | `06` | Madera, Merced, Fresno, Imperial, Shasta + *Santa Clara* | 101 (83 + 18) | 19.0% | 6.4% | 90 (54) | 6 |
| **NY** | `36` | Niagara, Chautauqua, St. Lawrence, Franklin, Delaware + *Bronx* | 90 (72 + 18) | 19.7% | 9.2% | 90 (54) | 3 |

---

## 6. Data Architecture & Provenance (5 BigQuery Tables)

Dataset located in `<project_id>.a4i_telehealth`:

| Table Name | Grain | Provenance & Description |
|---|---|---|
| `cdc_tract_health_utilization` | 1 row / tract | **100% Empirical** CDC PLACES (`cwsq-ngmh`) routine annual checkup prevalence, diabetes, hypertension, and disability rates. |
| `acs_income_and_device_ownership` | 1 row / tract | **Empirical Public Record** U.S. Census ACS internet subscriptions, device ownership, vehicle access, poverty rates, and `audit_*` demographic shares. |
| `fcc_broadband_coverage_by_tract` | 1 row / tract | **Modeled** Broadband Serviceable Location (BSL) speed-tier counts calibrated to FCC Broadband Data Collection (BDC) and ACS baselines. |
| `active_health_facilities_registry` | 1 row / organization | **Empirical Public Record** CMS NPPES Type-2 (Organizational only; zero individual providers) safety-net clinics and HRSA HPSA scores. |
| `historical_facility_closures_10yr` | 1 row / closure | **Empirical Public Record** UNC Sheps Center rural hospital closures and deactivated CMS Type-2 clinic facilities. |

---

## 7. Critical Methodological & Modeling Rules

1. **Target Leakage Prohibition:**
   - Never include `routine_checkup_within_1yr_pct` or `state_mean_checkup_pct` as features in `CREATE MODEL`.
   - Because `checkup_gap_pct_pts = state_mean_checkup_pct - routine_checkup_within_1yr_pct`, including them causes artificial R^2 = 1.0 leakage and washes out broadband/device weights.
2. **Collinearity Elimination:**
   - Drop one of the duplicate modeled BSL columns (`unserved_bsl_under_25_3_count` equals `satellite_only_bsl_count` across every row). Retaining both splits attribution weights arbitrarily in `ML.EXPLAIN_PREDICT`.
3. **Algorithmic Bias Guardrail (Equity Audit):**
   - Deliberately exclude race/ethnicity variables (`audit_black_share`, `audit_hispanic_share`, etc.) from model training.
   - Use these features strictly during the post-allocation audit to verify that resources are distributed equitably across vulnerable populations.
4. **Data Type Preservation:**
   - Always store `census_tract_geoid` (11 chars) and `county_fips` (5 chars) as `STRING` to preserve leading zeroes (e.g., Alabama `01`, California `06`).

---

## 8. Technology Stack

- **Agent Framework:** Google Cloud **Agent Development Kit (ADK)** in Python.
- **Foundation Model:** **Gemini** for multi-turn reasoning, trade-off analysis, and grant brief drafting.
- **Data & ML Engine:** Google **BigQuery** and **BigQuery ML** (`LINEAR_REG` / `BOOSTED_TREE_REGRESSOR` with `ENABLE_GLOBAL_EXPLAIN = TRUE`).
- **Tool Protocol:** **Model Context Protocol (MCP)** via Google-managed MCP servers (BigQuery MCP server or MCP Toolbox for Databases).
- **Deployment:** Google **Cloud Run** or **Agent Runtime**.
- **Agentic Dev Environment:** **Antigravity IDE & CLI (`agy`)**.

---

## 9. Evaluation Rubric

Submissions are evaluated out of **100 points (+10 bonus)** across 4 core dimensions:

- **Impact & Insight (30 pts):** Would a state broadband or rural-health director defend this allocation plan before a legislative or grant committee?
- **Technical Execution (30 pts):** End-to-end operational ADK agent leveraging MCP, custom tools, and live BigQuery `ML.EXPLAIN_PREDICT`.
- **Rigor & Judgment (25 pts):** Strict target-leakage avoidance, transparent distinction between empirical and modeled data, and quantitative Equity Audit reporting.
- **Craft & Communication (15 pts):** Clear problem-to-solution narrative delivered via pitch deck and a <= 3-minute video demonstration.
- **Bonus: Range (+10 pts):** Extensions such as budget-constrained mathematical optimization, transit routing (Google Maps Routes API), or multi-agent coordinator workflows.
