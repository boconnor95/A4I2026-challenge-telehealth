"""
triage_rules.py - Intervention Matching Engine
Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity

Translates BigQuery ML.EXPLAIN_PREDICT feature attributions, empirical CDC checkup gaps,
and spatial facility closure proximities into defensible resource allocations:
1. Wireline broadband subsidies
2. Cellular-enabled tablet lending kits
3. Community telehealth kiosks (libraries / FQHCs)
4. Mobile clinic health vans
5. Community health worker navigation
"""

from typing import Dict, Any, List

# Standardized Unit Costs
INTERVENTION_COSTS = {
    "Mobile Clinic Health Van": 75000,
    "Cellular-Enabled Tablet Lending Kit": 1200,
    "Community Telehealth Kiosk": 15000,
    "Wireline Broadband Last-Mile Subsidy": 120000,
    "Community Health Worker Navigation": 5000,
}

def match_tract_intervention(
    census_tract_geoid: str,
    predicted_gap_pts: float,
    top_barriers: List[str],
    unserved_bsl_share: float,
    cellular_only_share: float,
    no_device_share: float,
    no_vehicle_share: float,
    nearest_safety_net_km: float,
    has_closure_within_25km: bool = True,
    rural_urban_context: str = "Rural"
) -> Dict[str, Any]:
    """
    Deterministic rule engine matching tract feature attributions and constraints to interventions.
    """
    primary_barrier = top_barriers[0] if top_barriers else ""
    secondary_barrier = top_barriers[1] if len(top_barriers) > 1 else ""

    # Rule 1: Double-Jeopardy Offline Desert (Mobile Clinic Health Van)
    # Hospital closed within 25km + severe vehicle poverty + broadband dead zone
    # In this condition, telehealth is non-viable; physical care must be deployed.
    if (
        has_closure_within_25km and 
        (no_vehicle_share > 0.15 or "no_vehicle_share" in (primary_barrier, secondary_barrier)) and
        (unserved_bsl_share > 0.20 or "unserved_bsl_share" in (primary_barrier, secondary_barrier))
    ):
        intervention = "Mobile Clinic Health Van"
        tier = "Tier 1: Physical Care Outreach"
        unit_cost = INTERVENTION_COSTS[intervention]
        justification = (
            f"Double-jeopardy offline desert: Tract is within 25 km of a closed facility, "
            f"{no_vehicle_share*100:.1f}% lack vehicles, and {unserved_bsl_share*100:.1f}% lack wireline broadband. "
            f"Video telehealth is physically and technically non-viable; mobile clinic van provides essential care."
        )

    # Rule 2: Hardware Poverty in Cellular Footprint (Cellular Tablet Lending Kit)
    # Cellular data exists, but households lack computing screens.
    elif (
        (no_device_share > 0.12 or "no_device_share" in (primary_barrier, secondary_barrier)) and
        cellular_only_share > 0.18 and
        unserved_bsl_share <= 0.25
    ):
        intervention = "Cellular-Enabled Tablet Lending Kit"
        tier = "Tier 2: Device Enablement"
        unit_cost = INTERVENTION_COSTS[intervention]
        justification = (
            f"Device poverty in cellular footprint: Cellular signal is present ({cellular_only_share*100:.1f}% cellular), "
            f"but {no_device_share*100:.1f}% lack computing screens. Providing cellular-enabled tablets enables immediate telehealth visits."
        )

    # Rule 3: Anchor Institution Vicinity (Community Telehealth Kiosk)
    # Accessible statutory safety-net clinic (FQHC) or county library nearby, but home digital barriers exist.
    elif (
        nearest_safety_net_km is not None and 
        nearest_safety_net_km <= 10.0 and 
        (no_device_share > 0.10 or unserved_bsl_share > 0.15)
    ):
        intervention = "Community Telehealth Kiosk"
        tier = "Tier 3: Anchor Institution"
        unit_cost = INTERVENTION_COSTS[intervention]
        justification = (
            f"Anchor proximity: Tract is {nearest_safety_net_km:.1f} km from an active safety-net clinic. "
            f"Installing a private telehealth kiosk at the clinic or local library resolves home connectivity barriers."
        )

    # Rule 4: Capital Broadband Infrastructure Deficit (Wireline Subsidies)
    # High unserved broadband serviceable locations (<25/3 Mbps).
    elif (
        unserved_bsl_share > 0.20 or 
        "unserved_bsl_share" in (primary_barrier, secondary_barrier)
    ):
        intervention = "Wireline Broadband Last-Mile Subsidy"
        tier = "Tier 4: Capital Infrastructure"
        unit_cost = INTERVENTION_COSTS[intervention]
        justification = (
            f"Severe broadband infrastructure gap: {unserved_bsl_share*100:.1f}% of BSL locations lack 25/3 Mbps wireline. "
            f"Requires capital grant subsidy to support last-mile fiber buildout."
        )

    # Rule 5: Navigation & Preventive Engagement (Community Health Worker)
    else:
        intervention = "Community Health Worker Navigation"
        tier = "Tier 5: Health Navigation"
        unit_cost = INTERVENTION_COSTS[intervention]
        justification = (
            f"Connectivity and infrastructure are moderate; primary checkup shortfall is driven by healthcare navigation "
            f"and appointment scheduling barriers."
        )

    return {
        "census_tract_geoid": census_tract_geoid,
        "predicted_gap_pts": predicted_gap_pts,
        "tier": tier,
        "intervention": intervention,
        "unit_cost": unit_cost,
        "primary_barrier": primary_barrier,
        "secondary_barrier": secondary_barrier,
        "justification": justification
    }
