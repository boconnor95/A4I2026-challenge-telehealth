"""
bq_tools.py - BigQuery ML & Spatial Proximity Tool Suite
Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity
"""

from typing import Dict, Any, List, Optional
from google.cloud import bigquery
from healthcare_assistant.tools.triage_rules import match_tract_intervention
from healthcare_assistant.tools.equity_audit import run_post_output_equity_audit

def get_bq_client(project_id: Optional[str] = None) -> bigquery.Client:
    return bigquery.Client(project=project_id)

def get_closure_impacted_tracts(
    project_id: str,
    dataset_id: str = "ms_a4i_telehealth",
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
      c.prior_facility_type AS closed_facility_type,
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
    dataset_id: str = "ms_a4i_telehealth",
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
      f.checkup_gap_pct_pts AS actual_gap_pct_pts,
      ROUND(predicted_checkup_gap_pct_pts, 2) AS predicted_gap_pct_pts,
      top_feature_attributions[OFFSET(0)].feature AS top_barrier_1,
      ROUND(top_feature_attributions[OFFSET(0)].attribution, 3) AS barrier_1_weight,
      top_feature_attributions[OFFSET(1)].feature AS top_barrier_2,
      ROUND(top_feature_attributions[OFFSET(1)].attribution, 3) AS barrier_2_weight,
      top_feature_attributions[OFFSET(2)].feature AS top_barrier_3,
      ROUND(top_feature_attributions[OFFSET(2)].attribution, 3) AS barrier_3_weight,
      f.unserved_bsl_share,
      f.cellular_only_share,
      f.no_device_share,
      f.no_vehicle_share,
      f.poverty_rate,
      f.uninsured_adults_pct,
      f.nearest_safety_net_km
    FROM ML.EXPLAIN_PREDICT(
      MODEL `{project_id}.{dataset_id}.checkup_gap_model`,
      (SELECT * FROM `{project_id}.{dataset_id}.v_tract_training_features`),
      STRUCT(3 AS top_k_features)
    ) f
    ORDER BY predicted_checkup_gap_pct_pts DESC;
    """
    predictions_df = client.query(explain_query).to_dataframe()

    names_query = f"""
    SELECT census_tract_geoid, county_name, county_fips
    FROM `{project_id}.{dataset_id}.acs_income_and_device_ownership`
    """
    names_df = client.query(names_query).to_dataframe()
    merged_df = predictions_df.merge(names_df, on="census_tract_geoid", how="left")

    if county_filter:
        merged_df = merged_df[merged_df["county_name"].isin(county_filter)]

    allocated_tracts = []
    unfunded_tracts = []
    total_allocated = 0.0

    for _, row in merged_df.iterrows():
        tract_dict = row.to_dict()
        intervention = match_tract_intervention(tract_dict)
        cost = intervention["unit_cost_usd"]

        record = {
            "census_tract_geoid": tract_dict["census_tract_geoid"],
            "county_name": tract_dict.get("county_name", "Unknown"),
            "county_fips": tract_dict.get("county_fips", "Unknown"),
            "predicted_checkup_gap_pct_pts": tract_dict["predicted_gap_pct_pts"],
            "actual_checkup_gap_pct_pts": tract_dict["actual_gap_pct_pts"],
            "top_barrier": tract_dict["top_barrier_1"],
            "top_barrier_weight": tract_dict["barrier_1_weight"],
            "secondary_barrier": tract_dict["top_barrier_2"],
            "recommended_intervention": intervention["name"],
            "unit_cost_usd": cost,
            "intervention_rationale": intervention["matched_rationale"]
        }

        if total_allocated + cost <= budget_limit:
            total_allocated += cost
            record["allocation_status"] = "FUNDED"
            allocated_tracts.append(record)
        else:
            record["allocation_status"] = "UNFUNDED_BUDGET_EXCEEDED"
            unfunded_tracts.append(record)

    equity_audit = run_post_output_equity_audit(
        project_id=project_id,
        dataset_id=dataset_id,
        prioritized_tracts=allocated_tracts
    )

    return {
        "budget_limit": budget_limit,
        "total_allocated": total_allocated,
        "remaining_budget": budget_limit - total_allocated,
        "total_tracts_evaluated": len(merged_df),
        "funded_tract_count": len(allocated_tracts),
        "unfunded_tract_count": len(unfunded_tracts),
        "allocated_tracts": allocated_tracts,
        "unfunded_tracts": unfunded_tracts,
        "equity_audit": equity_audit
    }
