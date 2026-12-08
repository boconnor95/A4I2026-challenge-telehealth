"""
triage_rules.py - Rule-Based Intervention Matcher
Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity

Translates structural barriers, ML attributions, and spatial context into
defensible resource allocations:
- Tier 1: Physical Care Outreach (Mobile Clinic Health Van) - $75,000
- Tier 2: Device Enablement (Cellular-Enabled Tablet Lending Kit) - $1,200
- Tier 3: Anchor Site (Community Telehealth Kiosk) - $15,000
- Tier 4: Infrastructure (Wireline Broadband Last-Mile Subsidy) - $120,000
- Tier 5: Preventive Navigation (Community Health Worker Navigation) - $5,000
"""

from typing import Dict, Any, List, Optional

INTERVENTION_COSTS = {
    "Mobile Clinic Health Van": 75000,
    "Cellular-Enabled Tablet Lending Kit": 1200,
    "Community Telehealth Kiosk": 15000,
    "Wireline Broadband Last-Mile Subsidy": 120000,
    "Community Health Worker Navigation": 5000,
}

def match_tract_intervention(
    predicted_gap: float = 0.0,
    top_barriers: Optional[List[str]] = None,
    unserved_bsl_share: float = 0.0,
    cellular_only_share: float = 0.0,
    no_device_share: float = 0.0,
    no_vehicle_share: float = 0.0,
    nearest_fqhc_km: float = 999.0,
    closure_within_25km: bool = True,
    # Compatibility aliases for test suites and alternate callers
    census_tract_geoid: Optional[str] = None,
    predicted_gap_pts: Optional[float] = None,
    nearest_safety_net_km: Optional[float] = None,
    has_closure_within_25km: Optional[bool] = None,
    **kwargs
) -> Dict[str, Any]:
    """
    Rule-based deterministic matching engine translating feature attributions
    and spatial variables into defensible intervention tiers.
    """
    gap = predicted_gap_pts if predicted_gap_pts is not None else predicted_gap
    nearest = nearest_safety_net_km if nearest_safety_net_km is not None else nearest_fqhc_km
    is_closure = has_closure_within_25km if has_closure_within_25km is not None else closure_within_25km
    barriers = top_barriers or []

    # Rule 1: Physical Care Outreach (Mobile Clinic Health Van)
    # High chronic disease / transit poverty + broadband dead zone + hospital closed
    if is_closure and no_vehicle_share > 0.18 and unserved_bsl_share > 0.20:
        return {
            "tier": "Tier 1: Physical Outreach",
            "intervention": "Mobile Clinic Health Van",
            "unit_cost": INTERVENTION_COSTS["Mobile Clinic Health Van"],
            "justification": "Tract suffers dual digital and physical isolation following hospital closure; virtual care is non-viable due to zero broadband and high transit poverty."
        }

    # Rule 2: Device Lending Kit (Cellular Tablet)
    # Cellular network is present, but households lack computing devices
    elif cellular_only_share > 0.25 and no_device_share > 0.15 and unserved_bsl_share <= 0.20:
        return {
            "tier": "Tier 2: Device Enablement",
            "intervention": "Cellular-Enabled Tablet Lending Kit",
            "unit_cost": INTERVENTION_COSTS["Cellular-Enabled Tablet Lending Kit"],
            "justification": "Cellular reception exists; the primary barrier is hardware affordability. Tablets enable immediate telehealth video visits."
        }

    # Rule 3: Community Telehealth Kiosk
    # Active anchor institution (FQHC clinic or public library) within accessible range
    elif nearest <= 8.0 and no_device_share > 0.12:
        return {
            "tier": "Tier 3: Anchor Site",
            "intervention": "Community Telehealth Kiosk",
            "unit_cost": INTERVENTION_COSTS["Community Telehealth Kiosk"],
            "justification": "Residents lack private home devices but live within accessible distance of an active statutory safety-net anchor institution."
        }

    # Rule 4: Capital Infrastructure Subsidy (Wireline Fiber)
    # High unserved broadband serviceable locations
    elif unserved_bsl_share > 0.25:
        return {
            "tier": "Tier 4: Infrastructure",
            "intervention": "Wireline Broadband Last-Mile Subsidy",
            "unit_cost": INTERVENTION_COSTS["Wireline Broadband Last-Mile Subsidy"],
            "justification": "Broadband serviceable locations completely lack wireline infrastructure; long-term digital equity requires fiber buildout."
        }

    # Fallback Default: Preventive Navigation
    else:
        return {
            "tier": "Tier 5: Preventive Navigation",
            "intervention": "Community Health Worker Navigation",
            "unit_cost": INTERVENTION_COSTS["Community Health Worker Navigation"],
            "justification": "Baseline connectivity is moderate; primary barrier is preventive care scheduling and digital health literacy."
        }

