"""
main.py - Cloud Run FastAPI Service Entrypoint
Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity
"""

import os
from typing import List, Optional
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
try:
    from agent.config import GOOGLE_CLOUD_PROJECT, BIGQUERY_DATASET, PORT
    from agent.agent import handle_planning_request, SYSTEM_PROMPT
    from agent.tools.ml_explain import query_ml_explain_predict
except ImportError:
    try:
        from .config import GOOGLE_CLOUD_PROJECT, BIGQUERY_DATASET, PORT
        from .agent import handle_planning_request, SYSTEM_PROMPT
        from .tools.ml_explain import query_ml_explain_predict
    except ImportError:
        from config import GOOGLE_CLOUD_PROJECT, BIGQUERY_DATASET, PORT
        from agent import handle_planning_request, SYSTEM_PROMPT
        from tools.ml_explain import query_ml_explain_predict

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

@app.get("/")
@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "service": "a4i-telehealth-agent",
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

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=PORT)
