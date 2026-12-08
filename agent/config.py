import os

GOOGLE_CLOUD_PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT", "qwiklabs-gcp-00-bf8ffd42eeb5")
BIGQUERY_DATASET = os.getenv("BIGQUERY_DATASET", "ms_a4i_telehealth")
BIGQUERY_LOCATION = os.getenv("BIGQUERY_LOCATION", "US")
MODEL_NAME = os.getenv("MODEL_NAME", os.getenv("GEMINI_MODEL", os.getenv("MODEL", "gemini-2.5-flash")))
PORT = int(os.getenv("PORT", 8080))

# In Google Cloud / Cloud Shell environments, default to Vertex AI if no static API key is set
if not os.getenv("GEMINI_API_KEY") and not os.getenv("GOOGLE_API_KEY"):
    os.environ.setdefault("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")
    os.environ.setdefault("GOOGLE_CLOUD_PROJECT", GOOGLE_CLOUD_PROJECT)
    os.environ.setdefault("GOOGLE_CLOUD_LOCATION", os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"))


