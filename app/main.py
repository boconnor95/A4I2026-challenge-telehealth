"""FastAPI server hosting the Interactive MS Delta Allocation UI (`app/static`)
while delegating conversational & triage reasoning directly to the `main` branch's
`agent/` package (`agent.closure_triage.agent` and `agent.agent`).
"""

from __future__ import annotations

import os
from pathlib import Path
import socket
from typing import Any
from urllib.parse import urlparse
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
os.environ.setdefault("MODEL", os.environ.get("ADK_MODEL", "gemini-2.5-flash"))

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
import google.auth
import google.auth.transport.requests
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.adk.tools.mcp_tool import McpToolset, StreamableHTTPConnectionParams
from google.adk.tools.toolbox_toolset import ToolboxToolset
from google.genai import types as genai_types
from pydantic import BaseModel, Field

# Import directly from `main` branch's existing `agent/` package (left 100% untouched)
from agent.agent import SYSTEM_PROMPT, handle_planning_request
from agent.closure_triage import agent as closure_triage_mod
from agent.tools.bq_tools import get_closure_impacted_tracts
from app import planner_engine as engine

PROJECT_ID = os.environ["GOOGLE_CLOUD_PROJECT"]
DATASET_ID = os.environ["BIGQUERY_DATASET"]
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


def _is_toolbox_reachable(url: str) -> bool:
    parsed = urlparse(url)
    host = parsed.hostname or "127.0.0.1"
    port = parsed.port or (443 if parsed.scheme == "https" else 80)
    try:
        with socket.create_connection((host, port), timeout=0.3):
            return True
    except OSError:
        return False


def get_closure_impact_tracts(radius_km: int = 25) -> dict[str, Any]:
    """Finds Mississippi census tracts within `radius_km` (default 25 km) of the 18
    facilities that closed in the last 10 years, returning each tract's nearest closed
    facility, closure year, and distance in km via `agent.tools.bq_tools`.
    """
    rows = get_closure_impacted_tracts(
        project_id=PROJECT_ID,
        dataset_id=DATASET_ID,
        buffer_km=float(radius_km),
    )
    distinct_geoids = sorted({str(r["census_tract_geoid"]) for r in rows})
    return {
        "radius_km": radius_km,
        "distinct_affected_tracts": len(distinct_geoids),
        "affected_tract_geoids": distinct_geoids[:25],
        "nearest_closure_matches": rows[:30],
    }


def allocate_grant_budget(budget_limit: float = 1_800_000.0) -> dict[str, Any]:
    """Runs the `main` branch's `agent.agent.handle_planning_request` end-to-end budget
    triage (`ML.EXPLAIN_PREDICT` + intervention rules + post-hoc Equity Audit) for a
    given grant budget ceiling in USD (default $1,800,000).
    """
    res = handle_planning_request(budget_limit=float(budget_limit))
    return {
        "status": res["status"],
        "budget_limit": res["budget_limit"],
        "total_allocated": res["total_allocated"],
        "remaining_budget": res["remaining_budget"],
        "total_tracts_evaluated": res["total_tracts_evaluated"],
        "total_tracts_funded": res["total_tracts_funded"],
        "top_funded_allocations": res["funded_allocations"][:15],
        "equity_audit": res["equity_audit"],
    }


# Configure `main`'s `closure_triage.root_agent` so it works seamlessly whether or not a
# local MCP Toolbox sidecar is running on 127.0.0.1:5000.
root_agent = closure_triage_mod.root_agent
if not _is_toolbox_reachable(closure_triage_mod.TOOLBOX_URL):
    bigquery_mcp = McpToolset(
        connection_params=StreamableHTTPConnectionParams(
            url="https://bigquery.googleapis.com/mcp",
        ),
        header_provider=_bigquery_mcp_header_provider,
        tool_name_prefix="bq_mcp_",
        tool_list_cache_ttl_seconds=300.0,
    )
    root_agent.tools = [
        t for t in root_agent.tools if not isinstance(t, ToolboxToolset)
    ] + [
        get_closure_impact_tracts,
        allocate_grant_budget,
        bigquery_mcp,
    ]
else:
    root_agent.tools = list(root_agent.tools) + [allocate_grant_budget]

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
        tracts = get_closure_impacted_tracts(
            project_id=PROJECT_ID,
            dataset_id=DATASET_ID,
            buffer_km=req.buffer_km or 25.0,
        )
        return {
            "buffer_km": req.buffer_km or 25.0,
            "impacted_tract_count": len(tracts),
            "tracts": tracts,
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
