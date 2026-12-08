"""
agent.py - Main ADK Agent and Gemini Orchestrator
Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity
"""

import os
from typing import Dict, Any, List, Optional
from agent.config import GOOGLE_CLOUD_PROJECT, BIGQUERY_DATASET, MODEL_NAME
from agent.tools.ml_explain import query_ml_explain_predict, check_closure_proximity
from agent.tools.triage_rules import match_tract_intervention
from agent.tools.equity_audit import run_post_output_equity_audit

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

def handle_planning_request(
    budget_limit: float = 1000000.0,
    county_filter: Optional[List[str]] = None,
    user_query: Optional[str] = None
) -> Dict[str, Any]:
    """
    Executes the end-to-end planning workflow:
    1. Runs ML.EXPLAIN_PREDICT against BigQuery ML checkup_gap_model
    2. Identifies tracts within 25 km of 18 historical Delta closures
    3. Matches interventions using triage_rules
    4. Allocates within budget ceiling
    5. Runs post-hoc demographic equity audit
    6. Returns structured allocation response
    """
    project_id = GOOGLE_CLOUD_PROJECT
    dataset_id = BIGQUERY_DATASET

    # 1. Fetch ML explain predictions
    tracts = query_ml_explain_predict(
        project_id=project_id,
        dataset_id=dataset_id,
        top_k=3,
        county_filter=county_filter
    )

    # 2. Check 25km closure proximity
    closure_map = check_closure_proximity(
        project_id=project_id,
        dataset_id=dataset_id,
        radius_km=25.0
    )

    allocated = []
    unfunded = []
    spent = 0.0

    # 3. Match interventions and allocate budget
    for t in tracts:
        geoid = t["census_tract_geoid"]
        pred_gap = float(t.get("predicted_gap_pct_pts") or 0.0)
        top_barriers = [
            t.get("top_barrier_1"),
            t.get("top_barrier_2"),
            t.get("top_barrier_3")
        ]
        unserved = float(t.get("unserved_bsl_share") or 0.0)
        cell_only = float(t.get("cellular_only_share") or 0.0)
        no_dev = float(t.get("no_device_share") or 0.0)
        no_veh = float(t.get("no_vehicle_share") or 0.0)
        nearest_fqhc = float(t.get("nearest_safety_net_km") or 999.0)
        is_closure = closure_map.get(geoid, True)  # Delta tracts

        decision = match_tract_intervention(
            predicted_gap=pred_gap,
            top_barriers=top_barriers,
            unserved_bsl_share=unserved,
            cellular_only_share=cell_only,
            no_device_share=no_dev,
            no_vehicle_share=no_veh,
            nearest_fqhc_km=nearest_fqhc,
            closure_within_25km=is_closure
        )

        cost = decision["unit_cost"]
        record = {
            "census_tract_geoid": geoid,
            "county_name": t.get("county_name", "Unknown"),
            "predicted_checkup_gap_pct_pts": pred_gap,
            "actual_checkup_gap_pct_pts": float(t.get("actual_gap_pct_pts") or 0.0),
            "top_barrier": t.get("top_barrier_1"),
            "top_barrier_weight": float(t.get("barrier_1_weight") or 0.0),
            "intervention_tier": decision["tier"],
            "intervention": decision["intervention"],
            "unit_cost_usd": cost,
            "justification": decision["justification"]
        }

        if spent + cost <= budget_limit:
            spent += cost
            record["allocation_status"] = "FUNDED"
            allocated.append(record)
        else:
            record["allocation_status"] = "UNFUNDED_BUDGET_EXCEEDED"
            unfunded.append(record)

    # 4. Run post-hoc equity audit on funded tracts
    funded_geoids = [a["census_tract_geoid"] for a in allocated]
    audit_res = run_post_output_equity_audit(
        project_id=project_id,
        dataset_id=dataset_id,
        selected_tract_ids=funded_geoids
    )

    return {
        "status": "SUCCESS",
        "system_role": "Mississippi Rural Health & Digital Equity Planning Assistant",
        "budget_limit": budget_limit,
        "total_allocated": spent,
        "remaining_budget": budget_limit - spent,
        "total_tracts_evaluated": len(tracts),
        "funded_tract_count": len(allocated),
        "unfunded_tract_count": len(unfunded),
        "allocated_tracts": allocated,
        "equity_audit": audit_res
    }
