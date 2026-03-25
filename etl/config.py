"""Shared configuration for the ETL pipeline and scoring module.

Loads database credentials from environment variables (with .env support)
and exposes scoring weights and source settings.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()

# ---------------------------------------------------------------------------
# Database
# ---------------------------------------------------------------------------
DB_HOST = os.getenv("POSTGRES_HOST", "localhost")
DB_PORT = int(os.getenv("POSTGRES_PORT", "5432"))
DB_NAME = os.getenv("POSTGRES_DB", "venture_stack")
DB_USER = os.getenv("POSTGRES_USER", "postgres")
DB_PASSWORD = os.getenv("POSTGRES_PASSWORD", "postgres")


def get_db_url() -> str:
    """Return a SQLAlchemy connection string."""
    return f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"


def get_db_connection():
    """Return a psycopg2 connection."""
    import psycopg2

    return psycopg2.connect(
        host=DB_HOST,
        port=DB_PORT,
        dbname=DB_NAME,
        user=DB_USER,
        password=DB_PASSWORD,
    )


# ---------------------------------------------------------------------------
# Lead scoring weights (each factor scored 0-25, total 0-100)
# ---------------------------------------------------------------------------
SCORING_WEIGHTS: dict[str, int] = {
    "industry_match": 25,
    "company_size": 25,
    "role_seniority": 25,
    "activity_recency": 25,
}

# ---------------------------------------------------------------------------
# Source configuration
# ---------------------------------------------------------------------------
DATA_DIR = Path(__file__).resolve().parent.parent / "data"
