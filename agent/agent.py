"""
agent.py - Main Google ADK Agent & Gemini Orchestrator
Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity

Exposes root_agent for Google ADK (adk web / adk api_server) and
handle_planning_request for FastAPI Cloud Run service.
"""

import os
import sys
from typing import Dict, Any, List, Optional

# Ensure package directory and its parent are in sys.path for robust discovery
_current_dir = os.path.dirname(os.path.abspath(__file__))
_parent_dir = os.path.dirname(_current_dir)
for _p in [_parent_dir, _current_dir]:
    if _p not in sys.path:
        sys.path.insert(0, _p)

try:
    from agent.config import GOOGLE_CLOUD_PROJECT, BIGQUERY_DATASET, MODEL_NAME
    from agent.tools.ml_explain import query_ml_explain_predict, check_closure_proximity
    from agent.tools.triage_rules import match_tract_intervention, INTERVENTION_COSTS
    from agent.tools.equity_audit import run_post_output_equity_audit
except ImportError:
    from config import GOOGLE_CLOUD_PROJECT, BIGQUERY_DATASET, MODEL_NAME
    from tools.ml_explain import query_ml_explain_predict, check_closure_proximity
    from tools.triage_rules import match_tract_intervention, INTERVENTION_COSTS
    from tools.equity_audit import run_post_output_equity_audit

# Google ADK Agent loader compatibility
try:
    from google.adk.agents import Agent
except ImportError:
    class Agent:
        """Fallback Agent class when google-adk is not yet installed."""
        def __init__(self, **kwargs):
            self.name = kwargs.get("name", "agent")
            self.model = kwargs.get("model", "gemini-2.5-flash")
            self.description = kwargs.get("description", "")
            self.instruction = kwargs.get("instruction", "")
            self.tools = kwargs.get("tools", [])

SYSTEM_PROMPT = """
You are the Mississippi Rural Health & Digital Equity Planning Assistant.
Your objective is to advise state broadband directors, health commissioners, and rural hospital
transition task forces on allocating fixed grant budgets across Mississippi Delta census tracts
impacted by 18 historical rural hospital and clinic closures (covering 65 census tracts).

You have access to tools that query BigQuery ML explainability models, spatial closure radiuses,
rule-based intervention matchers, and post-hoc demographic equity audits.

Core Guidelines:
1. Ground every recommendation in BigQuery ML.EXPLAIN_PREDICT feature attributions (unserved broadband,
   cellular-only share, lack of computing devices, lack of personal vehicle, distance to nearest safety net).
2. Differentiate clearly between tracts where virtual care works (cellular coverage present, tablet kit needed)
   versus tracts where telehealth fails (broadband dead zone + transit poverty -> weekly mobile health van).
3. Strictly adhere to health equity standards: zero demographic target leakage during training; all race,
   ethnicity, and poverty metrics are audited post-hoc to verify equitable resource distribution.
4. Present board-ready, transparent grant allocation tables with clear justifications and unit costs within
   the allocated budget ceiling ($1,000,000 standard budget).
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

    import math
    try:
        from agent.tools.triage_rules import UNSERVED_BSL_P67
    except ImportError:
        from tools.triage_rules import UNSERVED_BSL_P67

    VAN_ANNUAL_COST = 450000.0
    VAN_TRACTS_PER_UNIT = 5
    TABLET_UNIT_COST = 1020.0
    TABLET_UPTAKE_RATE = 0.5
    KIOSK_UNIT_COST = 12000.0
    CHW_UNIT_COST = 5000.0
    FIBER_UNIT_COST = 5450.0

    allocated = []
    unfunded = []
    monitored = []
    phase1_table = []
    funded_van_tracts = []
    spent_phase1 = 0.0
    tier_counts: Dict[str, int] = {}

    # 3. Phase 1: Match interventions and allocate budget in priority order
    for t in tracts:
        geoid = t["census_tract_geoid"]
        pred_gap = float(t.get("predicted_gap_pct_pts") or 0.0)
        actual_gap = float(t.get("actual_gap_pct_pts") or 0.0)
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
        is_closure = bool(closure_map.get(geoid, False))
        uninsured_pct = t.get("uninsured_adults_pct")
        no_dev_count = int(t.get("hh_no_computing_device_count") or 0)
        unserved_bsl_count = int(t.get("unserved_bsl_under_25_3_count") or 0)

        decision = match_tract_intervention(
            predicted_gap=pred_gap,
            top_barriers=top_barriers,
            unserved_bsl_share=unserved,
            cellular_only_share=cell_only,
            no_device_share=no_dev,
            no_vehicle_share=no_veh,
            nearest_fqhc_km=nearest_fqhc,
            closure_within_25km=is_closure,
            actual_gap_pct_pts=actual_gap,
            uninsured_adults_pct=uninsured_pct,
            unserved_bsl_count=unserved_bsl_count,
        )

        tier = decision["tier"]
        interv = decision["intervention"]
        is_monitor = (actual_gap <= 0.0) or (decision.get("status_note") == "monitor")

        if interv == "Mobile Clinic Health Van":
            current_vans = math.ceil(len(funded_van_tracts) / VAN_TRACTS_PER_UNIT)
            next_vans = math.ceil((len(funded_van_tracts) + 1) / VAN_TRACTS_PER_UNIT)
            new_vans_triggered = next_vans - current_vans
            cost = new_vans_triggered * VAN_ANNUAL_COST
            units = new_vans_triggered
            if new_vans_triggered > 0:
                cost_basis = "Assumed: $450,000/yr van covering up to 5 tracts (Advisory Board via Pew)"
            else:
                cost_basis = "Assumed: $0 incremental (shared $450,000/yr van, Advisory Board via Pew)"
        elif interv == "Cellular-Enabled Tablet Lending Kit":
            units = int(round(no_dev_count * TABLET_UPTAKE_RATE))
            cost = units * TABLET_UNIT_COST
            cost_basis = "Assumed: $1,020/household x 50% uptake of no-device households (VA OIG)"
        elif interv == "Community Telehealth Kiosk":
            units = 1
            cost = KIOSK_UNIT_COST
            cost_basis = "Assumed: $12,000/kiosk (NM libraries)"
        elif interv == "Community Health Worker Navigation":
            if is_monitor:
                units = 0
                cost = 0.0
                cost_basis = "Assumed: $0 (monitor only; actual gap <= 0, listed not funded)"
            else:
                units = 1
                cost = CHW_UNIT_COST
                cost_basis = "Assumed: $5,000/tract (team estimate, unsourced)"
        elif interv == "Wireline Broadband Last-Mile Subsidy":
            units = unserved_bsl_count
            cost = units * FIBER_UNIT_COST
            cost_basis = "Assumed: $5,450/location (NTIA BEAD MS)"
        else:
            units = 1
            cost = float(decision["unit_cost"])
            cost_basis = decision.get("cost_basis", "")

        record = {
            "census_tract_geoid": geoid,
            "county_name": t.get("county_name", "Unknown"),
            "predicted_checkup_gap_pct_pts": pred_gap,
            "actual_checkup_gap_pct_pts": actual_gap,
            "top_barrier": t.get("top_barrier_1"),
            "top_barrier_weight": float(t.get("barrier_1_weight") or 0.0),
            "intervention_tier": tier,
            "intervention": interv,
            "units": units,
            "unit_cost_usd": cost,
            "cost_basis": cost_basis,
            "justification": decision["justification"]
        }

        phase1_row = {
            "tract": geoid,
            "county": t.get("county_name", "Unknown"),
            "gap": actual_gap,
            "tier": tier,
            "intervention": interv,
            "units": units,
            "cost": cost,
            "cost_basis": cost_basis,
        }

        if is_monitor:
            record["allocation_status"] = "MONITOR"
            phase1_row["status"] = "MONITOR"
            monitored.append(record)
            tier_counts["Monitor (CHW, $0)"] = tier_counts.get("Monitor (CHW, $0)", 0) + 1
        elif spent_phase1 + cost <= budget_limit:
            spent_phase1 += cost
            record["allocation_status"] = "FUNDED"
            phase1_row["status"] = "FUNDED"
            allocated.append(record)
            tier_counts[tier] = tier_counts.get(tier, 0) + 1
            if interv == "Mobile Clinic Health Van":
                funded_van_tracts.append(t)
        else:
            record["allocation_status"] = "UNFUNDED_BUDGET_EXCEEDED"
            record["unfunded_reason"] = (
                f"Requires ${cost:,.0f}, exceeds remaining budget ${budget_limit - spent_phase1:,.0f}"
            )
            phase1_row["status"] = "UNFUNDED_BUDGET_EXCEEDED"
            phase1_row["reason"] = record["unfunded_reason"]
            unfunded.append(record)

        phase1_table.append(phase1_row)

    vans_needed = math.ceil(len(funded_van_tracts) / VAN_TRACTS_PER_UNIT) if funded_van_tracts else 0

    # 3b. Phase 2: Fiber anchor builds for funded van tracts with unserved_bsl_share >= p67
    remaining_after_p1 = budget_limit - spent_phase1
    phase2_fiber_table = []
    spent_phase2 = 0.0
    remaining = remaining_after_p1

    p2_candidates = [
        t for t in funded_van_tracts
        if float(t.get("unserved_bsl_share") or 0.0) >= UNSERVED_BSL_P67
    ]
    p2_candidates.sort(key=lambda x: float(x.get("actual_gap_pct_pts") or 0.0), reverse=True)

    for c in p2_candidates:
        if remaining < FIBER_UNIT_COST:
            break
        unserved_cnt = int(c.get("unserved_bsl_under_25_3_count") or 0)
        locs_funded = min(unserved_cnt, math.floor(remaining / FIBER_UNIT_COST))
        if locs_funded > 0:
            p2_cost = locs_funded * FIBER_UNIT_COST
            spent_phase2 += p2_cost
            remaining -= p2_cost
            phase2_fiber_table.append({
                "tract": c["census_tract_geoid"],
                "county": c.get("county_name", "Unknown"),
                "gap": float(c.get("actual_gap_pct_pts") or 0.0),
                "unserved_bsl_share": float(c.get("unserved_bsl_share") or 0.0),
                "unserved_bsl_total": unserved_cnt,
                "locations_funded": locs_funded,
                "cost": p2_cost,
                "cost_basis": "Assumed: $5,450/location (NTIA BEAD MS)",
            })

    total_spent = spent_phase1 + spent_phase2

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
        "total_allocated": total_spent,
        "remaining_budget": remaining,
        "total_tracts_evaluated": len(tracts),
        "funded_tract_count": len(allocated),
        "unfunded_tract_count": len(unfunded),
        "allocated_tracts": allocated,
        "equity_audit": audit_res,
        "phase1_table": phase1_table,
        "phase2_fiber_table": phase2_fiber_table,
        "vans_needed": vans_needed,
        "total_phase1": spent_phase1,
        "total_phase2": spent_phase2,
        "total_spent": total_spent,
        "remaining": remaining,
        "tier_counts": tier_counts,
    }


# ============================================================================
# Google ADK Callable Tools
# ============================================================================

def plan_telehealth_allocations(
    budget_limit: float = 1000000.0,
    county_filter: Optional[str] = None
) -> Dict[str, Any]:
    """
    Executes an end-to-end grant allocation workflow for rural Mississippi Delta tracts:
    1. Fetches ML.EXPLAIN_PREDICT checkup gap predictions and top barrier drivers
    2. Identifies tracts within 25 km of hospital/clinic closures
    3. Matches interventions (Mobile Clinic Van, Tablet Kit, Kiosk, Wireline Fiber, Navigator)
    4. Allocates budget sequentially within the specified ceiling
    5. Runs demographic equity audit comparing funded cohort vs. MS state baseline

    Args:
        budget_limit: Total available grant budget in USD (default $1,000,000)
        county_filter: Optional comma-separated county names (e.g. 'Coahoma, Sunflower')
    """
    cf = [c.strip() for c in county_filter.split(",")] if county_filter else None
    return handle_planning_request(budget_limit=budget_limit, county_filter=cf)


def explain_tract_barriers(
    county_name: Optional[str] = None,
    top_k: int = 3
) -> List[Dict[str, Any]]:
    """
    Queries BigQuery ML.EXPLAIN_PREDICT against checkup_gap_model to return the predicted
    checkup gaps and top barrier feature attributions for census tracts.

    Args:
        county_name: Optional county name filter (e.g. 'Coahoma', 'Bolivar', 'Sunflower')
        top_k: Number of top barrier features to return per tract (default 3)
    """
    filter_list = [county_name] if county_name else None
    return query_ml_explain_predict(
        project_id=GOOGLE_CLOUD_PROJECT,
        dataset_id=BIGQUERY_DATASET,
        top_k=top_k,
        county_filter=filter_list
    )


def recommend_intervention_for_tract(
    predicted_gap: float,
    unserved_bsl_share: float,
    cellular_only_share: float,
    no_device_share: float,
    no_vehicle_share: float,
    nearest_fqhc_km: float,
    closure_within_25km: bool = True
) -> Dict[str, Any]:
    """
    Applies deterministic triage rules to assign intervention tier, intervention type,
    unit cost, and clinical/logistical rationale for a single census tract.

    Args:
        predicted_gap: Predicted checkup gap in percentage points below state mean
        unserved_bsl_share: Share of broadband serviceable locations unserved (>0.20 is dead zone)
        cellular_only_share: Share of households with cellular-only internet
        no_device_share: Share of households with no computing device
        no_vehicle_share: Share of households with no personal vehicle available
        nearest_fqhc_km: Distance in km to nearest statutory safety-net clinic (FQHC)
        closure_within_25km: True if tract is within 25 km of a closed hospital/clinic
    """
    return match_tract_intervention(
        predicted_gap=predicted_gap,
        unserved_bsl_share=unserved_bsl_share,
        cellular_only_share=cellular_only_share,
        no_device_share=no_device_share,
        no_vehicle_share=no_vehicle_share,
        nearest_fqhc_km=nearest_fqhc_km,
        closure_within_25km=closure_within_25km
    )


def get_closure_impacted_tracts(radius_km: float = 25.0) -> Dict[str, bool]:
    """
    Returns census tracts situated within proximity radius of any of the 18 historical
    rural hospital or clinic closures in Mississippi.

    Args:
        radius_km: Spatial radius threshold in kilometers (default 25.0 km)
    """
    return check_closure_proximity(
        project_id=GOOGLE_CLOUD_PROJECT,
        dataset_id=BIGQUERY_DATASET,
        radius_km=radius_km
    )


def run_equity_audit(selected_tract_ids: List[str]) -> Dict[str, Any]:
    """
    Runs a post-hoc demographic equity audit on a list of selected census tracts,
    comparing Black/BIPOC share, poverty rate, and vehicle deficit against MS state averages.

    Args:
        selected_tract_ids: List of 11-digit census tract GEOID strings
    """
    return run_post_output_equity_audit(
        project_id=GOOGLE_CLOUD_PROJECT,
        dataset_id=BIGQUERY_DATASET,
        selected_tract_ids=selected_tract_ids
    )


# ============================================================================
# ADK Root Agent Definition
# ============================================================================

root_agent = Agent(
    name="healthcare_assistant",
    model=MODEL_NAME,
    description="Mississippi Rural Health & Digital Equity Planning Assistant. Optimizes telehealth, device, and mobile clinic allocations following hospital closures.",
    instruction=SYSTEM_PROMPT,
    tools=[
        plan_telehealth_allocations,
        explain_tract_barriers,
        recommend_intervention_for_tract,
        get_closure_impacted_tracts,
        run_equity_audit,
    ]
)
