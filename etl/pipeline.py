"""ETL pipeline: Extract from CSV → Transform → Load into PostgreSQL.

Idempotent — uses INSERT ... ON CONFLICT DO UPDATE so running the
pipeline twice against the same source produces the same result.

Usage:
    python -m etl.pipeline --venture-id 1 --source data/sample_companies.csv
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path

import psycopg2.extras
from sqlalchemy import create_engine, text

from etl.config import get_db_url, get_db_connection
from etl.scoring import score_all_leads

# ---------------------------------------------------------------------------
# Extract
# ---------------------------------------------------------------------------

def extract_from_csv(filepath: Path) -> list[dict]:
    """Read a CSV file and return a list of row dicts."""
    with open(filepath, newline="", encoding="utf-8") as fh:
        reader = csv.DictReader(fh)
        return [row for row in reader]


# ---------------------------------------------------------------------------
# Transform
# ---------------------------------------------------------------------------

def transform_companies(raw: list[dict]) -> list[dict]:
    """Clean and deduplicate company records."""
    seen_domains: set[str] = set()
    cleaned: list[dict] = []

    for row in raw:
        domain = (row.get("domain") or "").strip().lower()
        if not domain or domain in seen_domains:
            continue
        seen_domains.add(domain)

        employee_count = row.get("employee_count")
        try:
            employee_count = int(employee_count) if employee_count else None
        except (ValueError, TypeError):
            employee_count = None

        cleaned.append({
            "venture_id": int(row["venture_id"]),
            "name": (row.get("name") or "").strip(),
            "domain": domain,
            "industry": (row.get("industry") or "").strip(),
            "employee_count": employee_count,
            "country": (row.get("country") or "").strip(),
        })

    return cleaned


def transform_contacts(raw: list[dict]) -> list[dict]:
    """Clean and deduplicate contact records."""
    seen_emails: set[str] = set()
    cleaned: list[dict] = []

    for row in raw:
        email = (row.get("email") or "").strip().lower()
        if not email or email in seen_emails:
            continue
        seen_emails.add(email)

        cleaned.append({
            "venture_id": int(row["venture_id"]),
            "company_domain": (row.get("company_domain") or "").strip().lower(),
            "first_name": (row.get("first_name") or "").strip(),
            "last_name": (row.get("last_name") or "").strip(),
            "email": email,
            "role": (row.get("role") or "").strip(),
            "seniority": (row.get("seniority") or "").strip(),
            "source": (row.get("source") or "").strip(),
        })

    return cleaned


# ---------------------------------------------------------------------------
# Load
# ---------------------------------------------------------------------------

def load_companies(engine, records: list[dict]) -> int:
    """Upsert company records. Returns the number of rows affected."""
    if not records:
        return 0

    stmt = text("""
        INSERT INTO companies (venture_id, name, domain, industry, employee_count, country)
        VALUES (:venture_id, :name, :domain, :industry, :employee_count, :country)
        ON CONFLICT (domain, venture_id) DO UPDATE SET
            name           = EXCLUDED.name,
            industry       = EXCLUDED.industry,
            employee_count = EXCLUDED.employee_count,
            country        = EXCLUDED.country
    """)

    with engine.begin() as conn:
        result = conn.execute(stmt, records)
        return result.rowcount


def load_contacts(engine, records: list[dict]) -> int:
    """Upsert contact records. Resolves company_id from domain.

    Returns the number of rows affected.
    """
    if not records:
        return 0

    stmt = text("""
        INSERT INTO contacts (venture_id, company_id, first_name, last_name, email, role, seniority, source)
        SELECT
            :venture_id,
            (SELECT id FROM companies WHERE domain = :company_domain AND venture_id = :venture_id LIMIT 1),
            :first_name,
            :last_name,
            :email,
            :role,
            :seniority,
            :source
        ON CONFLICT (email, venture_id) DO UPDATE SET
            first_name = EXCLUDED.first_name,
            last_name  = EXCLUDED.last_name,
            role       = EXCLUDED.role,
            seniority  = EXCLUDED.seniority,
            source     = EXCLUDED.source
    """)

    with engine.begin() as conn:
        result = conn.execute(stmt, records)
        return result.rowcount


def refresh_scores() -> int:
    """Recompute lead scores and upsert into lead_scores table."""
    scored = score_all_leads()
    if not scored:
        return 0

    conn = get_db_connection()
    cur = conn.cursor()

    psycopg2.extras.execute_values(
        cur,
        """
        INSERT INTO lead_scores (lead_id, venture_id, score, factors, scored_at)
        VALUES %s
        ON CONFLICT (lead_id) DO UPDATE SET
            score     = EXCLUDED.score,
            factors   = EXCLUDED.factors,
            scored_at = EXCLUDED.scored_at
        """,
        [
            (lead_id, venture_id, score, psycopg2.extras.Json(factors), "NOW()")
            for lead_id, venture_id, score, factors in scored
        ],
    )

    affected = cur.rowcount
    conn.commit()
    cur.close()
    conn.close()
    return affected


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------

def run_pipeline(venture_id: int, source_path: Path) -> None:
    """Run the full ETL pipeline for a single venture and data source."""
    engine = create_engine(get_db_url())

    print(f"Extracting from {source_path} ...")
    raw = extract_from_csv(source_path)
    print(f"  {len(raw)} raw rows")

    # Determine record type from CSV columns
    sample = raw[0] if raw else {}
    if "domain" in sample and "email" not in sample:
        print("Detected company records — transforming ...")
        records = transform_companies(raw)
        print(f"  {len(records)} clean companies")
        affected = load_companies(engine, records)
        print(f"  {affected} companies upserted")
    elif "email" in sample:
        print("Detected contact records — transforming ...")
        records = transform_contacts(raw)
        print(f"  {len(records)} clean contacts")
        affected = load_contacts(engine, records)
        print(f"  {affected} contacts upserted")
    else:
        print("Unrecognised CSV format. Expected columns: domain (companies) or email (contacts).")
        return

    # Refresh lead scores after new data
    print("Refreshing lead scores ...")
    scored = refresh_scores()
    print(f"  {scored} scores updated")

    print("Pipeline complete.")


def main() -> None:
    """CLI entry point."""
    parser = argparse.ArgumentParser(description="Run the ETL pipeline")
    parser.add_argument("--venture-id", type=int, required=True, help="Target venture ID")
    parser.add_argument("--source", type=Path, required=True, help="Path to source CSV")
    args = parser.parse_args()

    if not args.source.exists():
        print(f"Source file not found: {args.source}")
        return

    run_pipeline(args.venture_id, args.source)


if __name__ == "__main__":
    main()
