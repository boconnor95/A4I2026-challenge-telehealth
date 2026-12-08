import os
from pathlib import Path

# Automatically discover and load .env file
try:
    from dotenv import load_dotenv
    for env_file in [
        Path.cwd() / ".env",
        Path(__file__).resolve().parent / ".env",
        Path(__file__).resolve().parent.parent / ".env",
    ]:
        if env_file.exists():
            load_dotenv(dotenv_path=env_file, override=False)
            break
except ImportError:
    pass

GOOGLE_CLOUD_PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT", "qwiklabs-gcp-00-bf8ffd42eeb5")
BIGQUERY_DATASET = os.getenv("BIGQUERY_DATASET", "ms_a4i_telehealth")
BIGQUERY_LOCATION = os.getenv("BIGQUERY_LOCATION", "US")
MODEL_NAME = os.getenv("MODEL_NAME", os.getenv("GEMINI_MODEL", os.getenv("MODEL", "gemini-2.5-flash")))
PORT = int(os.getenv("PORT", 8080))

# Enforce Vertex AI settings for Google Cloud / Cloud Shell environment
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = os.getenv("GOOGLE_GENAI_USE_VERTEXAI", "TRUE")
os.environ["GOOGLE_CLOUD_PROJECT"] = GOOGLE_CLOUD_PROJECT
os.environ["GOOGLE_CLOUD_LOCATION"] = os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1")




