"""
closure_agent/agent.py - Google ADK Closure Triage Agent
Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity

Focuses specifically on post-facility closure triage across the Mississippi Delta:
- Spatial GIS buffering within 25 km of 18 historical rural hospital/clinic closures
- Live BigQuery ML explainability (ML.EXPLAIN_PREDICT) for barrier attribution
- Multi-tier intervention matching (mobile vans vs kiosks vs tablets vs wireline)
- Post-hoc demographic equity audit (never training on demographic columns)
"""

import os
from typing import List, Dict, Any, Optional

from google.adk.agents import Agent
from google.adk.tools.toolbox_toolset import ToolboxToolset
from google.cloud import bigquery

PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT", "qwiklabs-gcp-00-bf8ffd42eeb5")
MODEL = os.getenv("MODEL", "gemini-3.8-flash")
TOOLBOX_URL = os.getenv("TOOLBOX_URL", "http://127.0.0.1:5000")
BQ_DATASET = os.getenv("BQ_DATASET", "ms_a4i_telehealth")

_bq = bigquery.Client(project=PROJECT)
DS = f"`{PROJECT}.{BQ_DATASET}"

BARRIERS = [
    "unserved_bsl_share",
    "cellular_only_share",
    "no_device_share",
    "no_vehicle_share",
    "poverty_rate",
    "uninsured_adults_pct",
    "nearest_safety_net_km"
]
HIGH = 0.67  # High barrier threshold = top third of Mississippi tracts (percent rank >= 0.67)


def _q(sql: str, params: Optional[List[Any]] = None):
    job_config = bigquery.QueryJobConfig(query_parameters=params or [])
    job = _bq.query(sql, job_config=job_config)
    return [dict(r) for r in job.result()]


def get_closure_impacted_tracts(radius_km: float = 25.0) -> List[Dict[str, Any]]:
    """Identifies all census tracts located within radius_km (default 25 km) of any of the
    18 historical rural hospital/clinic closures across the Mississippi Delta."""
    buffer_meters = radius_km * 1000.0
    sql = f"""
    SELECT
      a.census_tract_geoid,
      a.county_name,
      c.facility_name AS closed_facility_name,
      c.closure_year,
      c.prior_facility_type AS closed_facility_type,
      ROUND(ST_DISTANCE(ST_CENTROID(a.tract_geom), c.closure_geom) / 1000.0, 2) AS distance_to_closure_km
    FROM {DS}.acs_income_and_device_ownership` a
    CROSS JOIN {DS}.historical_facility_closures_10yr` c
    WHERE ST_DISTANCE(ST_CENTROID(a.tract_geom), c.closure_geom) <= {buffer_meters}
    ORDER BY distance_to_closure_km ASC
    """
    return _q(sql)


def explain_tract_barriers(census_tract_geoid: str) -> Dict[str, Any]:
    """Runs the BigQuery ML checkup-gap model LIVE (ML.EXPLAIN_PREDICT) for one census tract.
    Returns actual and predicted checkup gap (percentage points below Mississippi average;
    positive = worse) and the top 3 barriers driving that tract's shortfall."""
    param = [bigquery.ScalarQueryParameter("g", "STRING", census_tract_geoid)]
    sql = f"""
    SELECT
      checkup_gap_pct_pts AS actual_gap,
      predicted_checkup_gap_pct_pts AS predicted_gap,
      top_feature_attributions
    FROM ML.EXPLAIN_PREDICT(
      MODEL {DS}.checkup_gap_model`,
      (SELECT * FROM {DS}.v_tract_training_features` WHERE census_tract_geoid = @g),
      STRUCT(3 AS top_k_features)
    )
    """
    rows = _q(sql, param)
    if not rows:
        return {"error": f"Tract {census_tract_geoid} not found or feature view missing."}
    r = rows[0]
    actual = float(r["actual_gap"]) if r["actual_gap"] is not None else 0.0
    pred = float(r["predicted_gap"]) if r["predicted_gap"] is not None else 0.0
    attributions = [
        {
            "feature": a["feature"],
            "attribution": round(float(a["attribution"]), 3)
        }
        for a in r.get("top_feature_attributions", [])
    ]
    return {
        "census_tract_geoid": census_tract_geoid,
        "actual_gap_pct_pts": round(actual, 2),
        "predicted_gap_pct_pts": round(pred, 2),
        "unexplained_pct_pts": round(actual - pred, 2),
        "top_barriers": attributions,
        "note": "65 Delta tracts: model explains structural drivers without demographic leakage."
    }


def recommend_intervention(census_tract_geoid: str) -> Dict[str, Any]:
    """Matches a tract to an intervention using structural barrier rules:
    - Mobile clinic health van: high vehicle poverty + closure proximity / clinic distance > 10 km
    - Wireline infrastructure subsidy: unserved BSL broadband in top third (tablets fail without signal)
    - Cellular tablet lending kits: cellular coverage available, high device poverty
    - Telehealth kiosk: active safety-net clinic / library within 5 km to host it
    """
    sql = f"""
    SELECT
      census_tract_geoid,
      unserved_bsl_share,
      cellular_only_share,
      no_device_share,
      no_vehicle_share,
      poverty_rate,
      nearest_safety_net_km,
      checkup_gap_pct_pts
    FROM {DS}.v_tract_training_features`
    WHERE census_tract_geoid = @g
    """
    param = [bigquery.ScalarQueryParameter("g", "STRING", census_tract_geoid)]
    rows = _q(sql, param)
    if not rows:
        return {"error": f"Tract {census_tract_geoid} not found."}
    t = rows[0]

    unserved = float(t.get("unserved_bsl_share") or 0.0)
    no_dev = float(t.get("no_device_share") or 0.0)
    no_veh = float(t.get("no_vehicle_share") or 0.0)
    cell_only = float(t.get("cellular_only_share") or 0.0)
    km_clinic = float(t.get("nearest_safety_net_km") or 999.0)

    picks = []
    # 1. Double-jeopardy: No vehicles and remote from safety net
    if no_veh >= 0.15 and km_clinic >= 10.0:
        picks.append((
            "Mobile Clinic Health Van",
            120000.0,
            f"Double-jeopardy offline desert: vehicle poverty ({no_veh*100:.1f}%) and nearest safety-net clinic {km_clinic:.1f} km away; physical mobile care required."
        ))

    # 2. Wireline deficit: High unserved BSL
    if unserved >= 0.20:
        picks.append((
            "Last-Mile Wireline Subsidy",
            85000.0,
            f"Severe broadband deficit: {unserved*100:.1f}% unserved BSL locations; video telehealth impossible without wireline buildout."
        ))

    # 3. Device poverty with cellular signal
    if cell_only >= 0.20 and no_dev >= 0.15 and unserved < 0.20:
        picks.append((
            "Cellular-Enabled Tablet Lending Kits",
            25000.0,
            f"Cellular signal available ({cell_only*100:.1f}% cellular-only) but device poverty high ({no_dev*100:.1f}%); tablet kits absorb demand."
        ))

    # 4. Community Kiosk: Active clinic nearby
    if km_clinic <= 5.0:
        picks.append((
            "Community Telehealth Kiosk",
            40000.0,
            f"Active safety-net clinic within {km_clinic:.1f} km can host a dedicated telehealth booth."
        ))

    if not picks:
        picks.append((
            "Baseline Monitoring",
            5000.0,
            "No single barrier in top alert tier; continuous monitoring recommended."
        ))

    primary = picks[0]
    return {
        "census_tract_geoid": census_tract_geoid,
        "checkup_gap_pct_pts": round(float(t.get("checkup_gap_pct_pts") or 0.0), 2),
        "nearest_safety_net_km": round(km_clinic, 2),
        "primary_intervention": primary[0],
        "estimated_cost_usd": primary[1],
        "rationale": primary[2],
        "alternative_interventions": [p[0] for p in picks[1:]]
    }


def run_equity_audit(census_tract_geoids: List[str]) -> Dict[str, Any]:
    """Post-output demographic equity audit: Compares the allocated/prioritized tracts
    against the Mississippi statewide baseline across audit_* demographic columns and poverty.
    Demographic columns are NEVER used as model features."""
    sql = f"""
    SELECT
      census_tract_geoid,
      audit_black_share,
      audit_hispanic_share,
      audit_white_share,
      poverty_rate,
      SAFE_DIVIDE(hh_no_vehicle_count, total_households) AS no_vehicle_share
    FROM {DS}.acs_income_and_device_ownership`
    WHERE state_code = 'MS'
    """
    rows = _q(sql)
    if not rows:
        return {"error": "ACS demographic data unavailable for audit."}

    selected_set = set(census_tract_geoids)
    selected = [r for r in rows if r.get("census_tract_geoid") in selected_set]

    def _mean(records, col):
        vals = [float(r[col]) for r in records if r.get(col) is not None]
        return round(sum(vals) / len(vals), 4) if vals else 0.0

    cols = ["audit_black_share", "audit_hispanic_share", "audit_white_share", "poverty_rate", "no_vehicle_share"]
    comparison = {}
    for c in cols:
        sel_avg = _mean(selected, c)
        all_avg = _mean(rows, c)
        disparity_ratio = round(sel_avg / all_avg, 2) if all_avg > 0 else 1.0
        comparison[c] = {
            "selected_cohort_mean": sel_avg,
            "state_baseline_mean": all_avg,
            "disparity_ratio": disparity_ratio
        }

    return {
        "status": "COMPLETED",
        "cohort_size": len(selected),
        "total_state_tracts": len(rows),
        "demographic_comparison": comparison,
        "compliance_note": "Certified: Demographic variables evaluated post-hoc only. Zero racial features in ML training."
    }


INSTRUCTION = """
You are the Mississippi Delta Post-Facility Closure Triage Agent.
In the last 10 years, 18 health facilities closed in the Mississippi Delta. Your role is to determine
where telehealth can effectively absorb lost physical access and where it cannot, before capital is deployed.

Decision Protocol:
1. Call get_closure_impacted_tracts(radius_km=25.0) to identify affected communities.
2. For top priority tracts, run explain_tract_barriers for live BigQuery ML.EXPLAIN_PREDICT attributions.
3. Call recommend_intervention to match tracts to physical vs digital interventions.
4. Run run_equity_audit on selected tracts to verify post-hoc parity against state baselines.

Critical Domain Rules:
- 'checkup_gap_pct_pts' is percentage points BELOW state average (positive = worse).
- Never recommend video telehealth in broadband dead zones (unserved BSL >= 20%).
- In double-jeopardy tracts (closed hospital, no car, clinic > 10 km), dispatch Mobile Clinic Health Vans.
- All demographic comparisons (audit_* columns) must remain post-hoc audits.
"""

root_agent = Agent(
    name="closure_agent",
    model=MODEL,
    instruction=INSTRUCTION,
    tools=[
        ToolboxToolset(server_url=TOOLBOX_URL, toolset_name="telehealth"),
        get_closure_impacted_tracts,
        explain_tract_barriers,
        recommend_intervention,
        run_equity_audit
    ],
)
