"""Schema constraint validation tests.

Verifies that the database enforces the constraints defined in
schema.sql — referential integrity, CHECK constraints, and
uniqueness guarantees.
"""

from __future__ import annotations

import psycopg2
import pytest


# ---------------------------------------------------------------------------
# Table existence
# ---------------------------------------------------------------------------

EXPECTED_TABLES = [
    "ventures", "companies", "contacts", "leads",
    "deals", "activities", "lead_scores",
]


@pytest.mark.parametrize("table", EXPECTED_TABLES)
def test_table_exists(cursor, table: str):
    """Every expected table exists in the public schema."""
    cursor.execute(
        "SELECT EXISTS ("
        "  SELECT 1 FROM information_schema.tables "
        "  WHERE table_schema = 'public' AND table_name = %s"
        ")",
        (table,),
    )
    assert cursor.fetchone()["exists"], f"Table {table} does not exist"


# ---------------------------------------------------------------------------
# Referential integrity — venture_id FK
# ---------------------------------------------------------------------------

def test_all_companies_reference_valid_venture(cursor):
    cursor.execute("""
        SELECT COUNT(*) AS orphans
        FROM companies c
        LEFT JOIN ventures v ON c.venture_id = v.id
        WHERE v.id IS NULL
    """)
    assert cursor.fetchone()["orphans"] == 0


def test_all_leads_reference_valid_contact(cursor):
    cursor.execute("""
        SELECT COUNT(*) AS orphans
        FROM leads l
        LEFT JOIN contacts c ON l.contact_id = c.id
        WHERE c.id IS NULL
    """)
    assert cursor.fetchone()["orphans"] == 0


def test_all_deals_reference_valid_lead(cursor):
    cursor.execute("""
        SELECT COUNT(*) AS orphans
        FROM deals d
        LEFT JOIN leads l ON d.lead_id = l.id
        WHERE l.id IS NULL
    """)
    assert cursor.fetchone()["orphans"] == 0


# ---------------------------------------------------------------------------
# CHECK constraints
# ---------------------------------------------------------------------------

def test_lead_status_constraint(cursor):
    """Only valid lead statuses exist in the data."""
    cursor.execute("SELECT DISTINCT status FROM leads")
    statuses = {row["status"] for row in cursor.fetchall()}
    valid = {"new", "contacted", "qualified", "won", "lost"}
    assert statuses.issubset(valid), f"Invalid statuses found: {statuses - valid}"


def test_deal_stage_constraint(cursor):
    """Only valid deal stages exist in the data."""
    cursor.execute("SELECT DISTINCT stage FROM deals")
    stages = {row["stage"] for row in cursor.fetchall()}
    valid = {"discovery", "proposal", "negotiation", "closed_won", "closed_lost"}
    assert stages.issubset(valid), f"Invalid stages found: {stages - valid}"


def test_lead_score_range(cursor):
    """All lead scores are between 0 and 100."""
    cursor.execute("""
        SELECT COUNT(*) AS violations
        FROM lead_scores
        WHERE score < 0 OR score > 100
    """)
    assert cursor.fetchone()["violations"] == 0


def test_deal_probability_range(cursor):
    """Deal probability is between 0 and 100."""
    cursor.execute("""
        SELECT COUNT(*) AS violations
        FROM deals
        WHERE probability < 0 OR probability > 100
    """)
    assert cursor.fetchone()["violations"] == 0


# ---------------------------------------------------------------------------
# Uniqueness
# ---------------------------------------------------------------------------

def test_company_domain_venture_unique(cursor):
    """No duplicate (domain, venture_id) pairs."""
    cursor.execute("""
        SELECT domain, venture_id, COUNT(*) AS cnt
        FROM companies
        WHERE domain IS NOT NULL
        GROUP BY domain, venture_id
        HAVING COUNT(*) > 1
    """)
    dupes = cursor.fetchall()
    assert len(dupes) == 0, f"Duplicate company domains: {dupes}"


def test_contact_email_venture_unique(cursor):
    """No duplicate (email, venture_id) pairs."""
    cursor.execute("""
        SELECT email, venture_id, COUNT(*) AS cnt
        FROM contacts
        GROUP BY email, venture_id
        HAVING COUNT(*) > 1
    """)
    dupes = cursor.fetchall()
    assert len(dupes) == 0, f"Duplicate contact emails: {dupes}"


def test_lead_score_one_per_lead(cursor):
    """Each lead has at most one score."""
    cursor.execute("""
        SELECT lead_id, COUNT(*) AS cnt
        FROM lead_scores
        GROUP BY lead_id
        HAVING COUNT(*) > 1
    """)
    dupes = cursor.fetchall()
    assert len(dupes) == 0, f"Multiple scores per lead: {dupes}"


# ---------------------------------------------------------------------------
# Data presence — ensures seed ran
# ---------------------------------------------------------------------------

def test_at_least_three_ventures(cursor):
    cursor.execute("SELECT COUNT(*) AS cnt FROM ventures")
    assert cursor.fetchone()["cnt"] >= 3


def test_leads_exist(cursor):
    cursor.execute("SELECT COUNT(*) AS cnt FROM leads")
    assert cursor.fetchone()["cnt"] > 0, "No leads found — did seed.py run?"
