"""
closure_agent/tools/triage.py - Closure Impact Spatial & ML Helper Tools
"""

import os
from typing import Dict, Any, List, Optional
from google.cloud import bigquery

def evaluate_closure_cohort(
    project_id: str,
    dataset_id: str = "ms_a4i_telehealth",
    buffer_km: float = 25.0,
    budget_limit: float = 1000000.0
) -> Dict[str, Any]:
    """
    Evaluates all tracts within buffer_km of 18 Delta closures, ranks them by
    predicted checkup gap, assigns interventions, and respects the budget limit.
    """
    client = bigquery.Client(project=project_id)
    buffer_meters = buffer_km * 1000.0

    query = f"""
    WITH impacted AS (
      SELECT DISTINCT
        a.census_tract_geoid,
        a.county_name,
        c.facility_name AS closed_facility_name,
        c.closure_year,
        c.prior_facility_type AS closed_facility_type,
        ROUND(ST_DISTANCE(ST_CENTROID(a.tract_geom), c.closure_geom) / 1000.0, 2) AS distance_to_closure_km
      FROM `{project_id}.{dataset_id}.acs_income_and_device_ownership` a
      CROSS JOIN `{project_id}.{dataset_id}.historical_facility_closures_10yr` c
      WHERE ST_DISTANCE(ST_CENTROID(a.tract_geom), c.closure_geom) <= {buffer_meters}
    ),
    ml_preds AS (
      SELECT
        f.census_tract_geoid,
        f.checkup_gap_pct_pts AS actual_gap,
        ROUND(predicted_checkup_gap_pct_pts, 2) AS predicted_gap,
        top_feature_attributions[OFFSET(0)].feature AS barrier_1,
        ROUND(top_feature_attributions[OFFSET(0)].attribution, 3) AS barrier_1_weight,
        top_feature_attributions[OFFSET(1)].feature AS barrier_2,
        ROUND(top_feature_attributions[OFFSET(1)].attribution, 3) AS barrier_2_weight,
        f.unserved_bsl_share,
        f.cellular_only_share,
        f.no_device_share,
        f.no_vehicle_share,
        f.poverty_rate,
        f.nearest_safety_net_km
      FROM ML.EXPLAIN_PREDICT(
        MODEL `{project_id}.{dataset_id}.checkup_gap_model`,
        (SELECT * FROM `{project_id}.{dataset_id}.v_tract_training_features`),
        STRUCT(3 AS top_k_features)
      ) f
    )
    SELECT
      i.census_tract_geoid,
      i.county_name,
      i.closed_facility_name,
      i.closure_year,
      i.closed_facility_type,
      i.distance_to_closure_km,
      m.actual_gap,
      m.predicted_gap,
      m.barrier_1,
      m.barrier_1_weight,
      m.barrier_2,
      m.barrier_2_weight,
      m.unserved_bsl_share,
      m.cellular_only_share,
      m.no_device_share,
      m.no_vehicle_share,
      m.poverty_rate,
      m.nearest_safety_net_km
    FROM impacted i
    INNER JOIN ml_preds m USING (census_tract_geoid)
    ORDER BY m.predicted_gap DESC
    """
    df = client.query(query).to_dataframe()

    allocations = []
    spent = 0.0

    for _, row in df.iterrows():
        no_veh = float(row.get("no_vehicle_share") or 0.0)
        unserved = float(row.get("unserved_bsl_share") or 0.0)
        cell_only = float(row.get("cellular_only_share") or 0.0)
        no_dev = float(row.get("no_device_share") or 0.0)
        clinic_km = float(row.get("nearest_safety_net_km") or 999.0)

        if no_veh >= 0.15 and clinic_km >= 10.0:
            intervention = "Mobile Clinic Health Van"
            cost = 120000.0
            rationale = "Double-jeopardy: high vehicle poverty and nearest clinic > 10 km"
        elif unserved >= 0.20:
            intervention = "Last-Mile Wireline Subsidy"
            cost = 85000.0
            rationale = "Severe broadband deficit (<25/3 Mbps); video telehealth infeasible"
        elif cell_only >= 0.20 and no_dev >= 0.15:
            intervention = "Cellular Tablet Lending Kit"
            cost = 25000.0
            rationale = "Cellular coverage present; device poverty addressed via subsidized tablets"
        elif clinic_km <= 5.0:
            intervention = "Community Telehealth Kiosk"
            cost = 40000.0
            rationale = "Partner safety-net clinic within 5 km to host telehealth station"
        else:
            intervention = "Targeted Outreach & Digital Literacy"
            cost = 15000.0
            rationale = "Moderate barrier profile; health literacy and subsidy navigation"

        is_funded = (spent + cost) <= budget_limit
        if is_funded:
            spent += cost

        allocations.append({
            "census_tract_geoid": row["census_tract_geoid"],
            "county_name": row["county_name"],
            "closed_facility_name": row["closed_facility_name"],
            "closed_facility_type": row["closed_facility_type"],
            "distance_to_closure_km": float(row["distance_to_closure_km"]),
            "predicted_gap_pts": float(row["predicted_gap"]),
            "top_barrier": row["barrier_1"],
            "matched_intervention": intervention,
            "cost_usd": cost,
            "funded": is_funded,
            "rationale": rationale
        })

    return {
        "budget_limit": budget_limit,
        "total_allocated": round(spent, 2),
        "remaining_budget": round(budget_limit - spent, 2),
        "total_impacted_tracts": len(allocations),
        "funded_tracts_count": sum(1 for a in allocations if a["funded"]),
        "allocations": allocations
    }
