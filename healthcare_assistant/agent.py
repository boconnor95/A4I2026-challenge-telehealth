"""
healthcare_assistant/agent.py - Google ADK & Gemini Telehealth Equity Planning Assistant
Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity
"""

import os
from typing import Dict, Any, List, Optional
from healthcare_assistant.config import GOOGLE_CLOUD_PROJECT, BIGQUERY_DATASET, MODEL_NAME
from healthcare_assistant.tools.bq_tools import (
    get_closure_impacted_tracts,
    explain_and_triage_tracts
)
from healthcare_assistant.tools.equity_audit import run_post_output_equity_audit

SYSTEM_PROMPT = """You are the Mississippi Rural Health & Digital Equity Planning Assistant.
Your objective is to advise state broadband directors and rural health planners on allocating fixed grant budgets
across Mississippi Delta census tracts impacted by 18 hospital and safety-net clinic closures.

CORE OPERATIONAL PRINCIPLES:
1. Explainability Before Allocation: Use BigQuery ML.EXPLAIN_PREDICT feature attributions to justify every recommendation.
2. The Double-Jeopardy Insight: In rural tracts near closed hospitals where households lack vehicles AND wireline broadband, video telehealth alone FAILS. You must deploy physical care (Mobile Clinic Health Vans).
3. Precision Intervention Matching:
   - Cellular Tablet Lending Kits: For tracts with LTE signal but computing hardware poverty.
   - Community Telehealth Kiosks: For tracts with active safety-net clinics (FQHCs) or libraries nearby.
   - Wireline Last-Mile Subsidies: For tracts with severe broadband serviceable location (BSL) deficits (<25/3 Mbps).
   - Mobile Clinic Health Vans: For isolated tracts in broadband dead zones with closed hospitals and high vehicle poverty.
4. Demographic Equity Guardrail: Always run and report the post-output Equity Audit comparing prioritized tracts against the Mississippi state baseline across poverty, vehicle access, and racial demographics. Never train the predictive model on demographics.
5. Board-Ready Artifacts: Provide structured, tabular allocation plans including census tract GEOID, county, predicted checkup gap, top structural barrier, matched intervention tier, unit cost, and equity disparity ratios.
"""

def handle_planning_request(
    budget_limit: float = 1000000.0,
    county_filter: Optional[List[str]] = None,
    user_query: Optional[str] = None
) -> Dict[str, Any]:
    """
    Executes the end-to-end planning workflow:
    1. Runs ML.EXPLAIN_PREDICT against BigQuery ML checkup_gap_model
    2. Matches interventions based on local structural barriers
    3. Allocates within budget ceiling
    4. Runs post-hoc demographic equity audit
    5. Returns structured allocation response
    """
    project_id = GOOGLE_CLOUD_PROJECT
    dataset_id = BIGQUERY_DATASET

    triage_output = explain_and_triage_tracts(
        project_id=project_id,
        dataset_id=dataset_id,
        budget_limit=budget_limit,
        county_filter=county_filter
    )

    return {
        "status": "SUCCESS",
        "system_role": "Mississippi Rural Health & Digital Equity Planning Assistant",
        "budget_limit": budget_limit,
        "total_allocated": triage_output["total_allocated"],
        "remaining_budget": triage_output["remaining_budget"],
        "total_tracts_evaluated": triage_output["total_tracts_evaluated"],
        "funded_tract_count": triage_output["funded_tract_count"],
        "unfunded_tract_count": triage_output["unfunded_tract_count"],
        "allocated_tracts": triage_output["allocated_tracts"],
        "equity_audit": triage_output["equity_audit"]
    }
