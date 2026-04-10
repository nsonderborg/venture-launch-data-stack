"""Shared fixtures for data quality tests.

Tests run against a live PostgreSQL instance — the same one used
by docker-compose. This is intentional: we want to validate the
real schema and data, not a mock.
"""

from __future__ import annotations

import os

import psycopg2
import psycopg2.extras
import pytest


@pytest.fixture(scope="session")
def db_conn():
    """Session-scoped database connection."""
    conn = psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "venture_stack"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD", "postgres"),
    )
    yield conn
    conn.close()


@pytest.fixture
def cursor(db_conn):
    """Auto-closing cursor with dict rows."""
    cur = db_conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    yield cur
    cur.close()
