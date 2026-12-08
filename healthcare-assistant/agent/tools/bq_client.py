"""
bq_client.py - BigQuery Client Connector
Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity
"""

import os
from typing import Optional
from google.cloud import bigquery
from agent.config import GOOGLE_CLOUD_PROJECT

def get_bq_client(project_id: Optional[str] = None) -> bigquery.Client:
    """
    Returns an authenticated BigQuery client for the active project.
    """
    project = project_id or GOOGLE_CLOUD_PROJECT or os.getenv("GOOGLE_CLOUD_PROJECT")
    return bigquery.Client(project=project)
