import os

GOOGLE_CLOUD_PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT", "qwiklabs-gcp-00-bf8ffd42eeb5")
BIGQUERY_DATASET = os.getenv("BIGQUERY_DATASET", "ms_a4i_telehealth")
BIGQUERY_LOCATION = os.getenv("BIGQUERY_LOCATION", "US")
MODEL_NAME = os.getenv("GEMINI_MODEL", "gemini-1.5-pro")
PORT = int(os.getenv("PORT", 8080))
