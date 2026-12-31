from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

ROOT_DIR = Path(__file__).resolve().parents[2]


def _project_path(env_name: str, default: str) -> Path:
    value = Path(os.getenv(env_name, default))
    return value if value.is_absolute() else ROOT_DIR / value


OLIST_RAW_DIR = _project_path("ATLAS_OLIST_RAW_DIR", "data/raw/olist")
DATA_DIR = _project_path("ATLAS_DATA_DIR", "data/processed/olist")
DB_PATH = _project_path("ATLAS_DB_PATH", "data/atlas_olist.duckdb")
ORDERS_FILE = DATA_DIR / "orders_enriched.csv"
ORDER_ITEMS_FILE = DATA_DIR / "order_items_enriched.csv"
REVIEW_DOCUMENTS_FILE = DATA_DIR / "review_documents.csv"
DATA_QUALITY_FILE = DATA_DIR / "data_quality.json"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-4-hydrogen")
MIN_SAMPLE_SIZE = int(os.getenv("ATLAS_MIN_SAMPLE_SIZE", "100"))
LOG_LEVEL = os.getenv("ATLAS_LOG_LEVEL", "INFO")
RAG_BACKEND = os.getenv("ATLAS_RAG_BACKEND", "tfidf").lower()
ATLAS_MCP_URL = os.getenv("ATLAS_MCP_URL", "http://localhost:8001/mcp")
