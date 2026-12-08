"""
triage_rules.py - Intervention Decision Rules Engine
Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity

Translates structural barriers into concrete resource allocations:
1. Mobile Clinic Health Vans
2. Community Telehealth Kiosks
3. Cellular-Enabled Tablet Kits
4. Last-Mile Wireline Subsidies
"""

from typing import Dict, Any

INTERVENTIONS = {
    "MOBILE_CLINIC_VAN": {
        "name": "Mobile Clinic Health Van",
        "description": "Physical mobile health clinic van providing hybrid chronic disease screenings and physician tele-consults.",
        "unit_cost_usd": 120000.0,
        "primary_trigger": "High vehicle poverty (>=15%), closure proximity, and nearest safety-net clinic >= 10 km."
    },
    "TELEHEALTH_KIOSK": {
        "name": "Community Telehealth Kiosk",
        "description": "HIPAA-compliant, high-speed acoustic booth in community centers, local libraries, or active FQHCs.",
        "unit_cost_usd": 40000.0,
        "primary_trigger": "Active safety net clinic within 5 km to host kiosk."
    },
    "CELLULAR_TABLET_KIT": {
        "name": "Cellular-Enabled Tablet Lending Kit",
        "description": "Pre-configured cellular tablets with subsidized 5G data plans loaned via public libraries and health clinics.",
        "unit_cost_usd": 25000.0,
        "primary_trigger": "High device poverty (>=15%), cellular data coverage, and low unserved broadband."
    },
    "WIRELINE_SUBSIDY": {
        "name": "Last-Mile Wireline Subsidy",
        "description": "Fiber/cable infrastructure capital subsidy to connect unserved broadband locations.",
        "unit_cost_usd": 85000.0,
        "primary_trigger": "High unserved broadband serviceable locations (unserved_bsl_share >= 0.20)."
    },
    "DIGITAL_HEALTH_LITERACY": {
        "name": "Targeted Outreach & Digital Literacy",
        "description": "Community health worker training, digital literacy workshops, and telehealth enrollment navigation.",
        "unit_cost_usd": 15000.0,
        "primary_trigger": "Moderate access gap with balanced barriers."
    }
}

def match_tract_intervention(tract_row: Dict[str, Any]) -> Dict[str, Any]:
    """
    Evaluates tract barrier metrics and matches the optimal intervention tier.
    """
    no_vehicle = float(tract_row.get("no_vehicle_share") or 0.0)
    unserved_bsl = float(tract_row.get("unserved_bsl_share") or 0.0)
    no_device = float(tract_row.get("no_device_share") or 0.0)
    cell_only = float(tract_row.get("cellular_only_share") or 0.0)
    nearest_clinic_km = float(tract_row.get("nearest_safety_net_km") or 999.0)

    # Rule 1: Double-jeopardy offline desert -> Physical Mobile Van
    if no_vehicle >= 0.15 and nearest_clinic_km >= 10.0:
        key = "MOBILE_CLINIC_VAN"
        rationale = f"Double-jeopardy offline desert: {no_vehicle*100:.1f}% vehicle poverty and nearest clinic is {nearest_clinic_km:.1f} km away. Telehealth alone cannot bridge this shortfall."

    # Rule 2: Unserved broadband dead zone -> Last-Mile Wireline Subsidy
    elif unserved_bsl >= 0.20:
        key = "WIRELINE_SUBSIDY"
        rationale = f"Severe broadband deficit: {unserved_bsl*100:.1f}% of BSL locations lack 25/3 Mbps wireline access. Hardware cannot connect without wireline investment."

    # Rule 3: Cellular available, device deficit -> Cellular Tablet Kit
    elif cell_only >= 0.20 and no_device >= 0.15 and unserved_bsl < 0.20:
        key = "CELLULAR_TABLET_KIT"
        rationale = f"Device poverty ({no_device*100:.1f}%) paired with viable cellular coverage ({cell_only*100:.1f}%). Subsidized cellular tablets bridge the access gap."

    # Rule 4: Active safety-net clinic nearby -> Community Kiosk
    elif nearest_clinic_km <= 5.0:
        key = "TELEHEALTH_KIOSK"
        rationale = f"Active statutory safety-net clinic located within {nearest_clinic_km:.1f} km can host and operate a high-speed telehealth booth."

    # Rule 5: Default targeted navigation
    else:
        key = "DIGITAL_HEALTH_LITERACY"
        rationale = "Balanced barrier indicators; deploy community health workers for navigation and literacy programs."

    selected = INTERVENTIONS[key].copy()
    selected["key"] = key
    selected["matched_rationale"] = rationale
    return selected
