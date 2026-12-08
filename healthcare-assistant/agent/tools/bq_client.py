"""
bq_client.py - BigQuery Client Connector
Agents for Impact 2026: Digital Connectivity & Telehealth Access Equity
"""

from __future__ import annotations
import os
from typing import Optional
try:
    from google.cloud import bigquery
except ImportError:
    bigquery = None
try:
    from agent.config import GOOGLE_CLOUD_PROJECT
except ImportError:
    try:
        from ..config import GOOGLE_CLOUD_PROJECT
    except ImportError:
        from config import GOOGLE_CLOUD_PROJECT

def get_bq_client(project_id: Optional[str] = None) -> bigquery.Client:
    """
    Returns an authenticated BigQuery client for the active project.
    """
    project = project_id or GOOGLE_CLOUD_PROJECT or os.getenv("GOOGLE_CLOUD_PROJECT")
    return bigquery.Client(project=project)
