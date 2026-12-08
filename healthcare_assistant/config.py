import os

GOOGLE_CLOUD_PROJECT = os.getenv("GOOGLE_CLOUD_PROJECT", "qwiklabs-gcp-00-bf8ffd42eeb5")
BIGQUERY_DATASET = os.getenv("BIGQUERY_DATASET", "ms_a4i_telehealth")
MODEL_NAME = os.getenv("MODEL_NAME", "gemini-3.8-flash")
PORT = int(os.getenv("PORT", "8080"))
TOOLBOX_URL = os.getenv("TOOLBOX_URL", "http://127.0.0.1:5000")
