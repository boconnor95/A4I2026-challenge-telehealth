"""
healthcare_assistant/main.py - Cloud Run FastAPI Service Entrypoint
Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity
"""

import os
from typing import List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
from healthcare_assistant.config import GOOGLE_CLOUD_PROJECT, BIGQUERY_DATASET, PORT
from healthcare_assistant.agent import handle_planning_request, SYSTEM_PROMPT
from healthcare_assistant.tools.bq_tools import get_closure_impacted_tracts

app = FastAPI(
    title="Mississippi Telehealth Access Equity Planning Assistant",
    description="Assistant for triage and intervention matching following hospital closures using BigQuery ML & Gemini",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

class TriageRequest(BaseModel):
    budget_limit: Optional[float] = 1000000.0
    county_filter: Optional[List[str]] = None
    user_query: Optional[str] = None

class ProximityRequest(BaseModel):
    buffer_km: Optional[float] = 25.0

@app.get("/")
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "healthcare-assistant",
        "project": GOOGLE_CLOUD_PROJECT,
        "dataset": BIGQUERY_DATASET
    }

@app.get("/prompt")
def get_prompt():
    return {"system_prompt": SYSTEM_PROMPT}

@app.post("/api/triage")
def run_triage(req: TriageRequest):
    try:
        result = handle_planning_request(
            budget_limit=req.budget_limit or 1000000.0,
            county_filter=req.county_filter,
            user_query=req.user_query
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/impacted-tracts")
def get_impacted_tracts(req: ProximityRequest):
    try:
        tracts = get_closure_impacted_tracts(
            project_id=GOOGLE_CLOUD_PROJECT,
            dataset_id=BIGQUERY_DATASET,
            buffer_km=req.buffer_km or 25.0
        )
        return {"buffer_km": req.buffer_km, "impacted_tract_count": len(tracts), "tracts": tracts}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT)
