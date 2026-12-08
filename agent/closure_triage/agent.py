import os

from google.adk.agents import Agent
from google.adk.tools.toolbox_toolset import ToolboxToolset
from google.cloud import bigquery

PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT")
MODEL = os.getenv("MODEL", "gemini-3.8-flash")
TOOLBOX_URL = os.getenv("TOOLBOX_URL", "http://127.0.0.1:5000")
_bq = bigquery.Client(project=PROJECT)
DS = f"`{PROJECT}.{os.getenv('BQ_DATASET', 'ms_a4i_telehealth')}"

BARRIERS = ["unserved_bsl_share", "cellular_only_share", "no_device_share",
            "no_vehicle_share", "diabetes_pct", "hypertension_pct"]
HIGH = 0.67  # high = top third of Mississippi tracts (percent rank)


def _q(sql, params):
    job = _bq.query(sql, job_config=bigquery.QueryJobConfig(query_parameters=params))
    return [dict(r) for r in job.result()]


def explain_tract_barriers(census_tract_geoid: str) -> dict:
    """Runs the BigQuery ML checkup-gap model LIVE (ML.EXPLAIN_PREDICT) for one census tract
    (11-character string id). Returns actual and predicted checkup gap (percentage points
    below the Mississippi average; positive = worse) and the top 3 barriers driving it."""
    g = [bigquery.ScalarQueryParameter("g", "STRING", census_tract_geoid)]
    rows = _q(f"""
      SELECT checkup_gap_pct_pts AS actual_gap,
             predicted_checkup_gap_pct_pts AS predicted_gap, top_feature_attributions
      FROM ML.EXPLAIN_PREDICT(MODEL {DS}.checkup_gap_model`,
        (SELECT * FROM {DS}.v_tract_features_keyed` WHERE census_tract_geoid = @g),
        STRUCT(3 AS top_k_features))""", g)
    if not rows:
        return {"error": f"tract {census_tract_geoid} not found"}
    r = rows[0]
    return {"census_tract_geoid": census_tract_geoid,
            "actual_gap_pct_pts": round(r["actual_gap"], 1),
            "predicted_gap_pct_pts": round(r["predicted_gap"], 1),
            "unexplained_pct_pts": round(r["actual_gap"] - r["predicted_gap"], 1),
            "top_barriers": [{"feature": a["feature"], "pct_pts": round(float(a["attribution"]), 2)}
                             for a in r["top_feature_attributions"]],
            "note": "65 tracts: use for explanation, not forecasting."}


def recommend_intervention(census_tract_geoid: str) -> dict:
    """Matches one tract to an intervention using explicit rules on how it ranks against all
    Mississippi tracts (top third = high): Wireline subsidy, Cellular tablet kits, Telehealth
    kiosk, or Mobile clinic van. Returns the decision, the rule that fired and the percentiles."""
    pr = ", ".join(f"PERCENT_RANK() OVER (ORDER BY {c}) AS {c}_pr" for c in BARRIERS)
    rows = _q(f"""
      SELECT * FROM (
        SELECT census_tract_geoid, km_to_nearest_clinic, checkup_gap_pct_pts, {pr}
        FROM {DS}.v_tract_features_keyed`)
      WHERE census_tract_geoid = @g""",
              [bigquery.ScalarQueryParameter("g", "STRING", census_tract_geoid)])
    if not rows:
        return {"error": f"tract {census_tract_geoid} not found"}
    t = rows[0]
    hi = {c: (t[f"{c}_pr"] or 0) >= HIGH for c in BARRIERS}
    km = t["km_to_nearest_clinic"] or 999
    picks = []
    if hi["unserved_bsl_share"]:
        picks.append(("Wireline infrastructure subsidy",
                      "unserved broadband in the top third; tablets would not connect here"))
    if hi["no_vehicle_share"] and (hi["diabetes_pct"] or hi["hypertension_pct"]) and km > 10:
        picks.append(("Mobile clinic van",
                      f"top-third no-vehicle and chronic disease, nearest clinic {km:.0f} km"))
    if not hi["unserved_bsl_share"] and hi["no_device_share"]:
        picks.append(("Cellular-enabled tablet kits",
                      "connectivity exists but device poverty is in the top third"))
    if km <= 5:
        picks.append(("Telehealth kiosk at the nearby clinic or library",
                      f"an active clinic within {km:.1f} km can host it"))
    if not picks:
        picks.append(("Monitor", "no barrier in the top third; not a priority this cycle"))
    return {"census_tract_geoid": census_tract_geoid,
            "checkup_gap_pct_pts": round(t["checkup_gap_pct_pts"], 1),
            "km_to_nearest_clinic": round(km, 1),
            "primary_intervention": picks[0][0], "why": picks[0][1],
            "also_consider": [p[0] for p in picks[1:]],
            "barrier_percentiles": {c: round(t[f"{c}_pr"] or 0, 2) for c in BARRIERS},
            "rule": "high = top third of Mississippi tracts (percent rank >= 0.67)"}


def run_equity_audit(census_tract_geoids: list[str]) -> dict:
    """Equity audit AFTER allocation: compares the selected tracts' audit_* demographic shares
    and poverty with all tracts in the dataset. Race is never a model input."""
    rows = _q(f"SELECT * FROM {DS}.acs_income_and_device_ownership`", [])
    sel = [r for r in rows if r.get("census_tract_geoid") in set(census_tract_geoids)]
    cols = [k for k in (rows[0].keys() if rows else []) if k.startswith("audit_")
            or k in ("poverty_rate", "no_vehicle_share")]

    def avg(rs, k):
        v = [r[k] for r in rs if isinstance(r.get(k), (int, float))]
        return round(sum(v) / len(v), 3) if v else None

    return {"selected_tracts": len(sel), "all_tracts": len(rows),
            "comparison": {k: {"selected": avg(sel, k), "all_tracts": avg(rows, k)} for k in cols},
            "note": "Audit of the output only; these columns never trained the model."}


INSTRUCTION = """
You are a planning assistant for Mississippi's rural health office. In the last 10 years,
18 health facilities closed in the Delta. Your user must decide where telehealth can replace
lost access and where it cannot, before grant money is committed.

Workflow for a closure-triage request:
1. Call get_closure_impact_tracts (radius 25 km unless asked) to find affected tracts.
2. For the 3-5 worst tracts, call explain_tract_barriers (live ML.EXPLAIN_PREDICT) and
   recommend_intervention.
3. Check the intervention matches the top barrier; if they disagree, say so.
4. Offer run_equity_audit on the selected tracts and report it with numbers.

Rules:
- The checkup gap is percentage points BELOW the Mississippi average; positive means worse.
- Never recommend tablets in a broadband dead zone; never claim telehealth replaces in-person
  care for tracts with no car and high chronic disease.
- Say which data is empirical (CDC PLACES, Census ACS, CMS, UNC Sheps closures) and which is
  MODELED (FCC broadband coverage).
- The model has 65 tracts: use it to explain barriers, not to forecast; describe the
  "unexplained" gap as something the data does not capture (e.g. the closure itself).
- Never use race to select tracts; race appears only in the equity audit. Never invent costs,
  budgets or policies; mark any assumption with "Assumed:".

Closure Triage Brief (max 300 words):
- Affected tracts: id, closed facility and distance, checkup gap
- Per tract: top barriers (pct points), intervention, why (the rule)
- Equity audit: selected vs all tracts, in numbers
- What we cannot tell you: 2-3 limits
"""

root_agent = Agent(
    name="closure_triage",
    model=MODEL,
    instruction=INSTRUCTION,
    tools=[ToolboxToolset(server_url=TOOLBOX_URL, toolset_name="telehealth"),
           explain_tract_barriers, recommend_intervention, run_equity_audit],
)
