"""
triage_rules.py - Rule-Based Intervention Matcher
Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity

Translates structural barriers, ML attributions, and spatial context into
defensible resource allocations:
- Tier 1: Physical Care Outreach (Weekly Mobile Clinic Health Van)
- Tier 2: Device Enablement (Cellular-Enabled Tablet Lending Kit)
- Tier 3: Anchor Site (Community Telehealth Kiosk)
- Tier 4: Infrastructure (Wireline Broadband Last-Mile Subsidy)
- Tier 5: Preventive Navigation (Community Health Worker Navigation)
"""

from typing import Dict, Any, List

def match_tract_intervention(
    predicted_gap: float,
    top_barriers: list,
    unserved_bsl_share: float,
    cellular_only_share: float,
    no_device_share: float,
    no_vehicle_share: float,
    nearest_fqhc_km: float,
    closure_within_25km: bool = True
) -> Dict[str, Any]:
    """
    Rule-based deterministic matching engine translating feature attributions
    and spatial variables into defensible intervention tiers.
    """
    # Rule 1: Physical Care Outreach (Mobile Clinic Van)
    # High chronic disease / transit poverty + broadband dead zone + hospital closed
    if closure_within_25km and no_vehicle_share > 0.18 and unserved_bsl_share > 0.20:
        return {
            "tier": "Tier 1: Physical Outreach",
            "intervention": "Weekly Mobile Clinic Health Van",
            "unit_cost": 75000,
            "justification": "Tract suffers dual digital and physical isolation following hospital closure; virtual care is non-viable due to zero broadband and high transit poverty."
        }

    # Rule 2: Device Lending Kit (Cellular Tablet)
    # Cellular network is present, but households lack computing devices
    elif cellular_only_share > 0.25 and no_device_share > 0.15 and unserved_bsl_share <= 0.20:
        return {
            "tier": "Tier 2: Device Enablement",
            "intervention": "Cellular-Enabled Tablet Lending Kit",
            "unit_cost": 1200,
            "justification": "Cellular reception exists; the primary barrier is hardware affordability. Tablets enable immediate telehealth video visits."
        }

    # Rule 3: Community Telehealth Kiosk
    # Active anchor institution (FQHC clinic or public library) within accessible range
    elif nearest_fqhc_km <= 8.0 and no_device_share > 0.12:
        return {
            "tier": "Tier 3: Anchor Site",
            "intervention": "Community Telehealth Kiosk (Library/FQHC)",
            "unit_cost": 15000,
            "justification": "Residents lack private home devices but live within accessible distance of an active statutory safety-net anchor institution."
        }

    # Rule 4: Capital Infrastructure Subsidy (Wireline Fiber)
    # High unserved broadband serviceable locations
    elif unserved_bsl_share > 0.25:
        return {
            "tier": "Tier 4: Infrastructure",
            "intervention": "Wireline Broadband Last-Mile Subsidy",
            "unit_cost": 120000,
            "justification": "Broadband serviceable locations completely lack wireline infrastructure; long-term digital equity requires fiber buildout."
        }

    # Fallback Default: Preventive Navigation
    else:
        return {
            "tier": "Tier 5: Preventive Navigation",
            "intervention": "Community Health Worker Navigation",
            "unit_cost": 5000,
            "justification": "Baseline connectivity is moderate; primary barrier is preventive care scheduling and digital health literacy."
        }
