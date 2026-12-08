"""
bq_tools.py - BigQuery ML & Spatial Proximity Tool Suite
Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity

Executes ML.EXPLAIN_PREDICT queries, spatial GIS buffers, and integrates with
triage rules and post-hoc equity audits.
"""

from typing import Dict, Any, List, Optional
from google.cloud import bigquery
from agent.tools.triage_rules import match_tract_intervention
from agent.tools.equity_audit import run_post_output_equity_audit

def get_bq_client(project_id: Optional[str] = None) -> bigquery.Client:
    return bigquery.Client(project=project_id)

def get_closure_impacted_tracts(
    project_id: str,
    dataset_id: str = "a4i_telehealth",
    buffer_km: float = 25.0
) -> List[Dict[str, Any]]:
    """
    Finds all tracts within buffer_km of 10-year closed facilities.
    """
    client = get_bq_client(project_id)
    buffer_meters = buffer_km * 1000.0

    query = f"""
    SELECT DISTINCT
      a.census_tract_geoid,
      a.county_name,
      a.county_fips,
      c.facility_name AS closed_facility_name,
      c.closure_year,
      ROUND(ST_DISTANCE(ST_CENTROID(a.tract_geom), c.closure_geom) / 1000.0, 2) AS distance_km
    FROM `{project_id}.{dataset_id}.acs_income_and_device_ownership` a
    CROSS JOIN `{project_id}.{dataset_id}.historical_facility_closures_10yr` c
    WHERE ST_DISTANCE(ST_CENTROID(a.tract_geom), c.closure_geom) <= {buffer_meters}
    ORDER BY distance_km ASC
    """
    df = client.query(query).to_dataframe()
    return df.to_dict(orient="records")

def explain_and_triage_tracts(
    project_id: str,
    dataset_id: str = "a4i_telehealth",
    budget_limit: float = 1000000.0,
    county_filter: Optional[List[str]] = None
) -> Dict[str, Any]:
    """
    Runs ML.EXPLAIN_PREDICT to obtain predicted checkup gaps and top 3 barriers per tract,
    matches interventions based on structural drivers, prioritizes tracts by gap,
    and allocates within the specified budget ceiling.
    """
    client = get_bq_client(project_id)

    explain_query = f"""
    SELECT
      f.census_tract_geoid,
      f.rural_urban_context,
      ROUND(f.checkup_gap_pct_pts, 2) AS actual_gap_pts,
      ROUND(e.predicted_checkup_gap_pct_pts, 2) AS predicted_gap_pts,
      e.top_feature_attributions[OFFSET(0)].feature AS top_barrier_1,
      ROUND(e.top_feature_attributions[OFFSET(0)].attribution, 3) AS weight_1,
      e.top_feature_attributions[OFFSET(1)].feature AS top_barrier_2,
      ROUND(e.top_feature_attributions[OFFSET(1)].attribution, 3) AS weight_2,
      e.top_feature_attributions[OFFSET(2)].feature AS top_barrier_3,
      ROUND(e.top_feature_attributions[OFFSET(2)].attribution, 3) AS weight_3,
      f.unserved_bsl_share,
      f.cellular_only_share,
      f.no_device_share,
      f.no_vehicle_share,
      f.nearest_safety_net_km,
      a.county_name
    FROM ML.EXPLAIN_PREDICT(
      MODEL `{project_id}.{dataset_id}.checkup_gap_model`,
      (SELECT * FROM `{project_id}.{dataset_id}.v_tract_training_features`),
      STRUCT(3 AS top_k_features)
    ) e
    JOIN `{project_id}.{dataset_id}.v_tract_training_features` f
      ON e.census_tract_geoid = f.census_tract_geoid
    JOIN `{project_id}.{dataset_id}.acs_income_and_device_ownership` a
      ON f.census_tract_geoid = a.census_tract_geoid
    ORDER BY e.predicted_checkup_gap_pct_pts DESC
    """

    df = client.query(explain_query).to_dataframe()

    if county_filter:
        df = df[df["county_name"].isin(county_filter)]

    # Fetch set of tracts impacted by 25km closures
    closure_tracts = set(t["census_tract_geoid"] for t in get_closure_impacted_tracts(project_id, dataset_id, 25.0))

    triage_results = []
    total_spend = 0.0
    allocated_geoids = []

    for _, row in df.iterrows():
        geoid = str(row["census_tract_geoid"])
        top_barriers = [row["top_barrier_1"], row["top_barrier_2"], row["top_barrier_3"]]
        
        match = match_tract_intervention(
            census_tract_geoid=geoid,
            predicted_gap_pts=float(row["predicted_gap_pts"]),
            top_barriers=top_barriers,
            unserved_bsl_share=float(row["unserved_bsl_share"]),
            cellular_only_share=float(row["cellular_only_share"]),
            no_device_share=float(row["no_device_share"]),
            no_vehicle_share=float(row["no_vehicle_share"]),
            nearest_safety_net_km=float(row["nearest_safety_net_km"]) if row["nearest_safety_net_km"] is not None else None,
            has_closure_within_25km=(geoid in closure_tracts),
            rural_urban_context=str(row["rural_urban_context"])
        )
        
        match["county_name"] = row["county_name"]
        match["actual_gap_pts"] = float(row["actual_gap_pts"])
        cost = match["unit_cost"]

        # Budget check
        if total_spend + cost <= budget_limit:
            match["funded"] = True
            total_spend += cost
            allocated_geoids.append(geoid)
        else:
            match["funded"] = False

        triage_results.append(match)

    # Run Equity Audit on funded tracts
    audit_results = run_post_output_equity_audit(project_id, allocated_geoids, state_code="MS", dataset_id=dataset_id)

    return {
        "budget_limit": budget_limit,
        "total_allocated": total_spend,
        "remaining_budget": budget_limit - total_spend,
        "total_tracts_evaluated": len(triage_results),
        "total_tracts_funded": len(allocated_geoids),
        "allocations": triage_results,
        "equity_audit": audit_results
    }
