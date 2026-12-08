# Healthcare Assistant

Comprehensive Mississippi Rural Health & Digital Equity Planning Assistant service built with **Google ADK**, **Gemini**, and **BigQuery ML**.

---

## Architecture & Directory Layout

```text
healthcare-assistant/
├── README.md
└── agent/
    ├── Dockerfile          # Cloud Run container specification
    ├── requirements.txt    # Python dependencies (google-adk[toolbox], bigquery, fastapi, etc.)
    ├── agent.py            # Main ADK agent and Gemini orchestrator
    ├── main.py             # FastAPI service entrypoint (/api/triage, /health, /prompt)
    ├── config.py           # Environment and project settings
    └── tools/
        ├── __init__.py     # Tools package exports
        ├── bq_client.py    # BigQuery client connector
        ├── ml_explain.py   # BigQuery ML.EXPLAIN_PREDICT & 25km closure proximity
        ├── triage_rules.py # Deterministic 5-tier intervention rules engine
        └── equity_audit.py # Post-hoc demographic auditor
```

---

## Step-by-Step Setup & Execution Guide

### Step 1: Environment Setup & Prerequisites

Ensure Google Cloud SDK is authenticated and configured to the Mississippi project:

```bash
# Verify active Google Cloud project and account
gcloud config set project qwiklabs-gcp-00-bf8ffd42eeb5
gcloud auth application-default login
```

Set required environment variables:

```bash
export GOOGLE_CLOUD_PROJECT=qwiklabs-gcp-00-bf8ffd42eeb5
export BIGQUERY_DATASET=ms_a4i_telehealth
export MODEL_NAME=gemini-2.5-flash
```

---

### Step 2: Install Dependencies

Navigate into the `healthcare-assistant/agent` directory and install dependencies:

```bash
cd healthcare-assistant/agent

# Install dependencies via pip
pip install -r requirements.txt
```

> [!NOTE]
> The dependencies include `google-adk[toolbox]>=2.0.0` which provides the Agent Development Kit runtime and the `adk` CLI tool suite.

---

### Step 3: Launching ADK Web (Interactive Agent Dev UI)

To launch the interactive **ADK Web UI** for testing and developing the agent in your browser:

#### Local Development:
```bash
adk web . --port 8000
```

#### In Google Cloud Shell or Remote Proxied Environments:
When running inside **Google Cloud Shell** with **Web Preview**, ADK Web enforces an origin check that returns `403 Forbidden` on static chunk requests (`/dev-ui/chunk-*.js`). To bypass this and allow Web Preview proxying, pass `--allow_origins="*"` and bind to `0.0.0.0`:

```bash
adk web . --allow_origins="*" --host 0.0.0.0 --port 8000
```
*(Or with `uv`: `uv run adk web . --allow_origins="*" --host 0.0.0.0 --port 8000`)*

Then open **Cloud Shell Web Preview** on port `8000`.

---

### Step 4: Run the FastAPI Service Locally

To run the REST API service locally:

```bash
python main.py
```
Or with uvicorn:
```bash
uvicorn main:app --host 0.0.0.0 --port 8080 --reload
```

Test the endpoints:
- **Health check:** `curl http://localhost:8080/health`
- **Triage run:** `curl -X POST http://localhost:8080/api/triage -H "Content-Type: application/json" -d '{"budget_limit": 1000000.0}'`
- **Closure impacted tracts:** `curl -X POST http://localhost:8080/api/impacted-tracts -H "Content-Type: application/json" -d '{"buffer_km": 25.0}'`

---

### Step 5: Deploy to Google Cloud Run

Deploy the containerized service directly to Cloud Run:

```bash
gcloud run deploy a4i-healthcare-assistant \
  --source ./healthcare-assistant/agent \
  --region us-central1 \
  --min-instances 1 \
  --allow-unauthenticated \
  --set-env-vars GOOGLE_CLOUD_PROJECT=qwiklabs-gcp-00-bf8ffd42eeb5,BIGQUERY_DATASET=ms_a4i_telehealth,MODEL_NAME=gemini-2.5-flash
```

---

## Key Capabilities & Methodological Rules

1. **Zero Target Leakage:** `routine_checkup_within_1yr_pct` and `state_mean_checkup_pct` are excluded from all feature sets.
2. **Zero Algorithmic Bias:** `audit_*` demographic columns are never fed into the ML model; they are evaluated strictly post-hoc in `equity_audit.py`.
3. **Double-Jeopardy Safeguard:** Tracts with high vehicle poverty (`>=15%`) and remote distance (`>=10 km`) from active safety-net clinics receive **Mobile Clinic Health Vans**, not digital telehealth screens.
4. **Transparent Attributions:** Every tract prioritization includes top 3 barrier weights from BigQuery `ML.EXPLAIN_PREDICT`.
