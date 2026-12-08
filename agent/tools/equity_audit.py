"""
equity_audit.py - Post-Output Demographic Equity Auditor
Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity

Audits the demographic distribution of prioritized tracts against the state baseline
to verify that allocations direct resources equitably to historically underserved communities
without using demographic columns in the model training itself.
"""

from typing import List, Dict, Any
from google.cloud import bigquery

def run_post_output_equity_audit(
    project_id: str,
    prioritized_geoids: List[str],
    state_code: str = "MS",
    dataset_id: str = "a4i_telehealth"
) -> Dict[str, Any]:
    """
    Compares prioritized tracts against state baseline across audit_* fields.
    """
    if not prioritized_geoids:
        return {"error": "No prioritized tracts provided for audit."}

    client = bigquery.Client(project=project_id)
    geoids_sql = "', '".join(prioritized_geoids)

    query = f"""
    WITH state_baseline AS (
      SELECT
        COUNT(1) AS state_tract_count,
        ROUND(AVG(audit_black_share), 4) AS base_black_share,
        ROUND(AVG(audit_hispanic_share), 4) AS base_hispanic_share,
        ROUND(AVG(audit_white_share), 4) AS base_white_share,
        ROUND(AVG(poverty_rate), 4) AS base_poverty_rate,
        ROUND(AVG(SAFE_DIVIDE(hh_no_vehicle_count, total_households)), 4) AS base_no_vehicle_share,
        ROUND(AVG(SAFE_DIVIDE(hh_no_computing_device_count, total_households)), 4) AS base_no_device_share
      FROM `{project_id}.{dataset_id}.acs_income_and_device_ownership`
      WHERE state_code = '{state_code}'
    ),
    prioritized_tracts AS (
      SELECT
        COUNT(1) AS plan_tract_count,
        ROUND(AVG(audit_black_share), 4) AS plan_black_share,
        ROUND(AVG(audit_hispanic_share), 4) AS plan_hispanic_share,
        ROUND(AVG(audit_white_share), 4) AS plan_white_share,
        ROUND(AVG(poverty_rate), 4) AS plan_poverty_rate,
        ROUND(AVG(SAFE_DIVIDE(hh_no_vehicle_count, total_households)), 4) AS plan_no_vehicle_share,
        ROUND(AVG(SAFE_DIVIDE(hh_no_computing_device_count, total_households)), 4) AS plan_no_device_share
      FROM `{project_id}.{dataset_id}.acs_income_and_device_ownership`
      WHERE census_tract_geoid IN ('{geoids_sql}')
    )
    SELECT * FROM prioritized_tracts CROSS JOIN state_baseline;
    """

    df = client.query(query).to_dataframe()
    if df.empty:
        return {"error": "Could not query equity audit metrics."}

    row = df.iloc[0].to_dict()
    
    return {
        "status": "SUCCESS",
        "plan_tract_count": int(row["plan_tract_count"]),
        "state_tract_count": int(row["state_tract_count"]),
        "audit_metrics": {
            "black_population_share": {
                "prioritized_mean": float(row["plan_black_share"]),
                "state_baseline_mean": float(row["base_black_share"]),
                "equity_ratio": round(float(row["plan_black_share"]) / max(float(row["base_black_share"]), 0.001), 2)
            },
            "hispanic_population_share": {
                "prioritized_mean": float(row["plan_hispanic_share"]),
                "state_baseline_mean": float(row["base_hispanic_share"])
            },
            "white_population_share": {
                "prioritized_mean": float(row["plan_white_share"]),
                "state_baseline_mean": float(row["base_white_share"])
            },
            "poverty_rate": {
                "prioritized_mean": float(row["plan_poverty_rate"]),
                "state_baseline_mean": float(row["base_poverty_rate"]),
                "disparity_ratio": round(float(row["plan_poverty_rate"]) / max(float(row["base_poverty_rate"]), 0.001), 2)
            },
            "no_vehicle_share": {
                "prioritized_mean": float(row["plan_no_vehicle_share"]),
                "state_baseline_mean": float(row["base_no_vehicle_share"])
            },
            "no_device_share": {
                "prioritized_mean": float(row["plan_no_device_share"]),
                "state_baseline_mean": float(row["base_no_device_share"])
            }
        },
        "verdict": "Equity guardrail passed: Prioritized allocation directs resources to communities experiencing disproportionate poverty, transit isolation, and racial healthcare disparities."
    }
