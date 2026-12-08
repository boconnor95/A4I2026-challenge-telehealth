"""FastAPI server hosting the Interactive MS Delta Allocation UI (`app/static`)
while delegating conversational & triage reasoning directly to the `main` branch's
`agent/` package (`agent.agent` and `agent.tools.*`).
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any
import uuid

_LOCAL_ADC = Path("/Users/boconnor/opt/anaconda3/envs/gcp-hackathon/gcloud/application_default_credentials.json")
if not os.environ.get("GOOGLE_APPLICATION_CREDENTIALS") and _LOCAL_ADC.is_file():
    os.environ["GOOGLE_APPLICATION_CREDENTIALS"] = str(_LOCAL_ADC)

os.environ.setdefault("GOOGLE_CLOUD_PROJECT", "qwiklabs-gcp-00-bf8ffd42eeb5")
os.environ.setdefault("GOOGLE_CLOUD_LOCATION", "us-central1")
os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")
os.environ.setdefault("BQ_DATASET", "ms_a4i_telehealth")
os.environ.setdefault("BIGQUERY_DATASET", "ms_a4i_telehealth")
os.environ.setdefault("A4I_DATASET", "ms_a4i_telehealth")
os.environ.setdefault("GEMINI_MODEL", os.environ.get("MODEL", "gemini-2.5-flash"))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
import google.auth
import google.auth.transport.requests
from google.adk.agents import LlmAgent
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams
from google.genai import types as genai_types
from pydantic import BaseModel, Field

# Import all agent orchestration & tool modules directly from `main`'s `agent/` & `agent/tools/`
from agent.agent import SYSTEM_PROMPT, handle_planning_request
from agent.tools.equity_audit import run_post_output_equity_audit
from agent.tools.ml_explain import check_closure_proximity, query_ml_explain_predict
from agent.tools.triage_rules import match_tract_intervention
from app import planner_engine as engine

PROJECT_ID = os.environ["GOOGLE_CLOUD_PROJECT"]
DATASET_ID = os.environ["BIGQUERY_DATASET"]
ADK_MODEL = os.environ.get("MODEL", "gemini-2.5-flash")
APP_NAME = "ms_delta_closure_triage"
STATIC_DIR = Path(__file__).parent / "static"

_cached_creds = None


def _bigquery_mcp_header_provider(_readonly_context=None) -> dict[str, str]:
    """Mints OAuth headers for Google's hosted BigQuery MCP server."""
    global _cached_creds
    if _cached_creds is None:
        _cached_creds, _ = google.auth.default(
            scopes=["https://www.googleapis.com/auth/cloud-platform"]
        )
    if not _cached_creds.valid or _cached_creds.expired or not _cached_creds.token:
        _cached_creds.refresh(google.auth.transport.requests.Request())
    return {
        "Authorization": f"Bearer {_cached_creds.token}",
        "x-goog-user-project": PROJECT_ID,
    }


VALID_COUNTIES = {
    "Leflore County",
    "Coahoma County",
    "Bolivar County",
    "Washington County",
    "Sunflower County",
    "Hinds County",
}


def _normalize_counties(raw: list[str]) -> list[str] | None:
    normalized: list[str] = []
    for item in raw:
        c = item.strip()
        if not c:
            continue
        full = c if c.lower().endswith("county") else f"{c} County"
        for valid in VALID_COUNTIES:
            if valid.lower() == full.lower():
                normalized.append(valid)
    return normalized or None


# ---------------------------------------------------------------------------
# ADK Tool Bindings Delegating Directly to `agent/tools/*` and `agent/agent.py`
# ---------------------------------------------------------------------------
def explain_tract_barriers(
    county_name: str = "",
    census_tract_geoid: str = "",
    limit: int = 10,
) -> dict[str, Any]:
    """Runs live `ML.EXPLAIN_PREDICT` via `agent.tools.ml_explain.query_ml_explain_predict`
    against `ms_a4i_telehealth.checkup_gap_model` to return predicted checkup gaps and top 3
    structural barrier attributions per Mississippi census tract.
    Valid counties: Leflore, Coahoma, Bolivar, Washington, Sunflower, Hinds.
    """
    counties = _normalize_counties([county_name]) if county_name.strip() else None
    rows = query_ml_explain_predict(
        project_id=PROJECT_ID,
        dataset_id=DATASET_ID,
        top_k=3,
        county_filter=counties,
    )
    if census_tract_geoid.strip():
        rows = [r for r in rows if str(r.get("census_tract_geoid")) == census_tract_geoid.strip()]
    cleaned = [{k: engine._clean_val(v) for k, v in r.items()} for r in rows[: max(1, limit)]]
    return {
        "dataset": DATASET_ID,
        "returned_tracts": len(cleaned),
        "tracts": cleaned,
    }


def get_closure_impact_tracts(radius_km: float = 25.0) -> dict[str, Any]:
    """Identifies Mississippi census tracts within `radius_km` (default 25 km) of the 18
    documented 10-year facility closures via `agent.tools.ml_explain.check_closure_proximity`.
    """
    closure_map = check_closure_proximity(
        project_id=PROJECT_ID,
        dataset_id=DATASET_ID,
        radius_km=float(radius_km),
    )
    geoids = sorted(closure_map.keys())
    return {
        "radius_km": radius_km,
        "impacted_tract_count": len(geoids),
        "impacted_tract_geoids": geoids,
    }


def recommend_tract_intervention(census_tract_geoid: str) -> dict[str, Any]:
    """Matches a single census tract to its recommended intervention tier and unit cost using
    `agent.tools.ml_explain` + `agent.tools.triage_rules.match_tract_intervention`.
    """
    rows = query_ml_explain_predict(project_id=PROJECT_ID, dataset_id=DATASET_ID, top_k=3)
    target = next((r for r in rows if str(r.get("census_tract_geoid")) == census_tract_geoid.strip()), None)
    if not target:
        return {"error": f"Tract {census_tract_geoid} not found in {DATASET_ID}"}
    closure_map = check_closure_proximity(project_id=PROJECT_ID, dataset_id=DATASET_ID, radius_km=25.0)
    decision = match_tract_intervention(
        predicted_gap=float(target.get("predicted_gap_pct_pts") or 0.0),
        top_barriers=[
            target.get("top_barrier_1"),
            target.get("top_barrier_2"),
            target.get("top_barrier_3"),
        ],
        unserved_bsl_share=float(target.get("unserved_bsl_share") or 0.0),
        cellular_only_share=float(target.get("cellular_only_share") or 0.0),
        no_device_share=float(target.get("no_device_share") or 0.0),
        no_vehicle_share=float(target.get("no_vehicle_share") or 0.0),
        nearest_fqhc_km=float(target.get("nearest_safety_net_km") or 999.0),
        closure_within_25km=bool(closure_map.get(census_tract_geoid.strip(), False)),
    )
    return {
        "census_tract_geoid": census_tract_geoid.strip(),
        "county_name": target.get("county_name"),
        "predicted_gap_pct_pts": engine._clean_val(target.get("predicted_gap_pct_pts")),
        "top_barriers": [
            target.get("top_barrier_1"),
            target.get("top_barrier_2"),
            target.get("top_barrier_3"),
        ],
        "closure_within_25km": bool(closure_map.get(census_tract_geoid.strip(), False)),
        "decision": decision,
    }


def run_equity_audit(census_tract_geoids: list[str]) -> dict[str, Any]:
    """Runs the post-output demographic Equity Audit via
    `agent.tools.equity_audit.run_post_output_equity_audit` comparing prioritized tracts
    against the Mississippi state baseline.
    """
    return run_post_output_equity_audit(
        project_id=PROJECT_ID,
        dataset_id=DATASET_ID,
        selected_tract_ids=list(census_tract_geoids),
    )


def allocate_grant_budget(
    budget_limit: float = 1_800_000.0,
    counties_csv: str = "",
) -> dict[str, Any]:
    """Executes `agent.agent.handle_planning_request` end-to-end (`ML.EXPLAIN_PREDICT` +
    25 km closure check + `match_tract_intervention` + `run_post_output_equity_audit`)
    under `budget_limit` USD (default $1,800,000).
    Leave `counties_csv` empty for all studied MS tracts, or pass any subset of:
    Leflore, Coahoma, Bolivar, Washington, Sunflower, Hinds.
    """
    counties = _normalize_counties(counties_csv.split(",")) if counties_csv.strip() else None
    res = handle_planning_request(
        budget_limit=float(budget_limit),
        county_filter=counties,
    )
    return {
        "status": res["status"],
        "budget_limit": res["budget_limit"],
        "total_allocated": res["total_allocated"],
        "remaining_budget": res["remaining_budget"],
        "total_tracts_evaluated": res["total_tracts_evaluated"],
        "funded_tract_count": res["funded_tract_count"],
        "unfunded_tract_count": res["unfunded_tract_count"],
        "allocated_tracts": res["allocated_tracts"][:20],
        "equity_audit": res["equity_audit"],
    }


bigquery_mcp = McpToolset(
    connection_params=StreamableHTTPConnectionParams(
        url="https://bigquery.googleapis.com/mcp",
    ),
    header_provider=_bigquery_mcp_header_provider,
    tool_name_prefix="bq_mcp_",
    tool_list_cache_ttl_seconds=300.0,
)

root_agent = LlmAgent(
    name="ms_telehealth_equity_agent",
    model=ADK_MODEL,
    instruction=SYSTEM_PROMPT,
    tools=[
        explain_tract_barriers,
        get_closure_impact_tracts,
        recommend_tract_intervention,
        run_equity_audit,
        allocate_grant_budget,
        bigquery_mcp,
    ],
)

app = FastAPI(
    title="MS Delta Post-Closure Telehealth & Broadband Equity Assistant",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

session_service = InMemorySessionService()
adk_runner = Runner(
    agent=root_agent,
    app_name=APP_NAME,
    session_service=session_service,
)


class PlanRequest(BaseModel):
    budget_usd: int = Field(default=1_800_000, ge=50_000, le=20_000_000)
    include_urban_comparator: bool = False
    counties: list[str] | None = None
    max_closure_distance_km: float | None = None
    max_tablet_tracts: int | None = None
    max_kiosk_tracts: int | None = None
    max_van_tracts: int | None = None
    max_wireline_tracts: int | None = None
    min_kiosk_near_fqhc: int = 0
    unit_costs: dict[str, int] | None = None


class ChatRequest(BaseModel):
    message: str
    session_id: str | None = None


class TriageRequest(BaseModel):
    budget_limit: float | None = 1_800_000.0
    county_filter: list[str] | None = None
    user_query: str | None = None


class ProximityRequest(BaseModel):
    buffer_km: float | None = 25.0


@app.get("/health")
@app.get("/api/health")
def health_check() -> dict[str, Any]:
    return {
        "status": "ok",
        "service": "a4i-telehealth-agent",
        "project": PROJECT_ID,
        "dataset": DATASET_ID,
        "agent": root_agent.name,
        "model": root_agent.model,
    }


@app.get("/prompt")
def get_prompt() -> dict[str, str]:
    return {"system_prompt": SYSTEM_PROMPT}


@app.post("/api/triage")
def run_triage(req: TriageRequest) -> dict[str, Any]:
    try:
        return handle_planning_request(
            budget_limit=req.budget_limit or 1_800_000.0,
            county_filter=req.county_filter,
            user_query=req.user_query,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/impacted-tracts")
def impacted_tracts(req: ProximityRequest) -> dict[str, Any]:
    try:
        radius = req.buffer_km or 25.0
        closure_map = check_closure_proximity(
            project_id=PROJECT_ID,
            dataset_id=DATASET_ID,
            radius_km=radius,
        )
        geoids = sorted(closure_map.keys())
        return {
            "buffer_km": radius,
            "impacted_tract_count": len(geoids),
            "impacted_tract_geoids": geoids,
        }
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.get("/api/bootstrap")
def bootstrap_data() -> dict[str, Any]:
    bundle = engine.load_tracts_and_facilities()
    default_plan = engine.optimize_allocation_plan(budget_usd=1_800_000)
    diagnostics = engine.get_model_diagnostics()
    memo_md = engine.generate_board_memo_markdown(default_plan, diagnostics)
    return {
        "tracts": bundle["tracts"],
        "facilities": bundle["facilities"],
        "closures": bundle["closures"],
        "plan": default_plan,
        "diagnostics": diagnostics,
        "memo_markdown": memo_md,
    }


@app.post("/api/plan")
def compute_plan(req: PlanRequest) -> dict[str, Any]:
    plan = engine.optimize_allocation_plan(
        budget_usd=req.budget_usd,
        include_urban_comparator=req.include_urban_comparator,
        counties=req.counties,
        max_closure_distance_km=req.max_closure_distance_km,
        max_tablet_tracts=req.max_tablet_tracts,
        max_kiosk_tracts=req.max_kiosk_tracts,
        max_van_tracts=req.max_van_tracts,
        max_wireline_tracts=req.max_wireline_tracts,
        min_kiosk_near_fqhc=req.min_kiosk_near_fqhc,
        unit_costs=req.unit_costs,
    )
    memo_md = engine.generate_board_memo_markdown(plan)
    return {"plan": plan, "memo_markdown": memo_md}


@app.get("/api/tract/{geoid}")
def get_tract_detail(geoid: str) -> dict[str, Any]:
    bundle = engine.load_tracts_and_facilities()
    match = next((t for t in bundle["tracts"] if t["census_tract_geoid"] == geoid), None)
    if not match:
        raise HTTPException(status_code=404, detail=f"Tract {geoid} not found")
    scored = engine.score_interventions_for_tract(match)
    return {"tract": match, "triage": scored}


@app.post("/api/chat")
async def chat_with_agent(req: ChatRequest) -> dict[str, Any]:
    msg = (req.message or "").strip()
    if not msg:
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    sid = req.session_id or f"planner-{uuid.uuid4().hex[:10]}"
    user_id = "ms_planner"

    existing = await session_service.get_session(app_name=APP_NAME, user_id=user_id, session_id=sid)
    if existing is None:
        await session_service.create_session(app_name=APP_NAME, user_id=user_id, session_id=sid)

    content = genai_types.Content(role="user", parts=[genai_types.Part.from_text(text=msg)])
    tool_calls: list[dict[str, Any]] = []
    final_chunks: list[str] = []

    async for event in adk_runner.run_async(user_id=user_id, session_id=sid, new_message=content):
        if event.content and event.content.parts:
            for part in event.content.parts:
                if getattr(part, "function_call", None):
                    fc = part.function_call
                    tool_calls.append({
                        "tool": fc.name,
                        "args": dict(fc.args) if fc.args else {},
                    })
        if event.is_final_response() and event.content and event.content.parts:
            for part in event.content.parts:
                if getattr(part, "text", None):
                    final_chunks.append(part.text)

    reply = "\n".join(final_chunks).strip() or "Completed tool analysis — ask a follow-up for details."
    return {
        "session_id": sid,
        "reply": reply,
        "tool_calls": tool_calls,
    }


if STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/", response_class=HTMLResponse)
def serve_index():
    index_file = STATIC_DIR / "index.html"
    if not index_file.is_file():
        return HTMLResponse("<h1>UI building...</h1>")
    return FileResponse(str(index_file))
