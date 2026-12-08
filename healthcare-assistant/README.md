# Healthcare Assistant

Comprehensive Mississippi Rural Health & Digital Equity Planning Assistant service.

## Architecture
```text
healthcare-assistant/
└── agent/
    ├── Dockerfile          # Container configuration for Google Cloud Run
    ├── requirements.txt    # Python dependencies
    ├── agent.py            # Main ADK agent and Gemini orchestrator
    ├── main.py             # FastAPI entrypoint (/api/triage, /health, /prompt)
    ├── config.py           # Environment and project settings
    └── tools/
        ├── __init__.py     # Tools package exports
        ├── bq_client.py    # BigQuery client connector
        ├── ml_explain.py   # BigQuery ML.EXPLAIN_PREDICT & 25km closure proximity
        ├── triage_rules.py # Rule-based deterministic intervention matcher
        └── equity_audit.py # Post-hoc demographic auditor
```

## Local Development & Testing
```bash
cd healthcare-assistant/agent
pip install -r requirements.txt
python main.py
```

## Cloud Run Deployment (Step 5 of plan-01.md)
```bash
gcloud run deploy a4i-healthcare-assistant \
  --source ./healthcare-assistant/agent \
  --region us-central1 \
  --min-instances 1 \
  --allow-unauthenticated \
  --set-env-vars GOOGLE_CLOUD_PROJECT=qwiklabs-gcp-00-bf8ffd42eeb5,BIGQUERY_DATASET=ms_a4i_telehealth
```
