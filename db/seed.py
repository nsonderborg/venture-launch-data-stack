"""Generate realistic synthetic data for 3 fictional SaaS ventures.

Produces ~200 companies, ~500 contacts, ~300 leads with a realistic
funnel distribution, plus deals, activities, and initial lead scores.

Usage:
    python db/seed.py
"""

from __future__ import annotations

import os
import random
from datetime import datetime, timedelta, timezone

import psycopg2
import psycopg2.extras
from dotenv import load_dotenv
from faker import Faker

load_dotenv()

fake = Faker()
Faker.seed(42)
random.seed(42)

# ---------------------------------------------------------------------------
# Venture definitions
# ---------------------------------------------------------------------------
VENTURES = [
    {
        "name": "Stackflow",
        "industry_focus": "Developer Tools",
        "founded_date": "2024-03-01",
        "industries": ["Software", "Cloud Infrastructure", "DevOps", "Cybersecurity", "Data Analytics"],
    },
    {
        "name": "Healbridge",
        "industry_focus": "Health Technology",
        "founded_date": "2024-06-15",
        "industries": ["Healthcare", "Biotech", "Telemedicine", "Medical Devices", "Health Insurance"],
    },
    {
        "name": "Recruitly",
        "industry_focus": "HR Technology",
        "founded_date": "2024-01-10",
        "industries": ["Staffing", "Human Resources", "Recruiting", "Workforce Management", "EdTech"],
    },
]

ROLES = [
    ("CTO", "C-level"),
    ("CEO", "C-level"),
    ("VP Engineering", "VP"),
    ("VP Sales", "VP"),
    ("VP Marketing", "VP"),
    ("Head of Product", "Director"),
    ("Engineering Manager", "Manager"),
    ("Marketing Manager", "Manager"),
    ("Sales Manager", "Manager"),
    ("Account Executive", "IC"),
    ("Software Engineer", "IC"),
    ("Product Manager", "Manager"),
    ("Data Analyst", "IC"),
    ("Growth Lead", "Director"),
    ("Head of Operations", "Director"),
]

SOURCES = ["website", "linkedin", "referral", "cold_outbound", "event"]
SOURCE_WEIGHTS = [25, 30, 20, 15, 10]

LEAD_STATUSES = ["new", "contacted", "qualified", "won", "lost"]
LEAD_STATUS_WEIGHTS = [40, 25, 20, 10, 5]

ACTIVITY_TYPES = ["email_sent", "demo_booked", "call", "meeting", "proposal_sent"]
ACTIVITY_TYPE_WEIGHTS = [35, 20, 25, 10, 10]

COUNTRIES = [
    "United States", "United Kingdom", "Germany", "Canada", "Australia",
    "France", "Netherlands", "Sweden", "Denmark", "Singapore",
]

# Deal stage mapped from lead status
DEAL_STAGES = {
    "qualified": ["discovery", "proposal", "negotiation"],
    "won": ["closed_won"],
    "lost": ["closed_lost"],
}

STAGE_PROBABILITY = {
    "discovery": 20,
    "proposal": 40,
    "negotiation": 60,
    "closed_won": 100,
    "closed_lost": 0,
}


def get_connection() -> psycopg2.extensions.connection:
    """Connect to PostgreSQL using environment variables with sensible defaults."""
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "venture_stack"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD", "postgres"),
    )


def _random_date(start: datetime, end: datetime) -> datetime:
    """Return a random datetime between *start* and *end*."""
    delta = end - start
    seconds = random.randint(0, int(delta.total_seconds()))
    return start + timedelta(seconds=seconds)


def seed() -> None:
    """Populate the database with synthetic data."""
    conn = get_connection()
    cur = conn.cursor()

    now = datetime.now(timezone.utc)
    one_year_ago = now - timedelta(days=365)

    # Clean slate
    cur.execute(
        "TRUNCATE ventures, companies, contacts, leads, deals, activities, lead_scores "
        "RESTART IDENTITY CASCADE"
    )

    # ------------------------------------------------------------------
    # Ventures
    # ------------------------------------------------------------------
    venture_ids: list[int] = []
    for v in VENTURES:
        cur.execute(
            "INSERT INTO ventures (name, industry_focus, founded_date) "
            "VALUES (%s, %s, %s) RETURNING id",
            (v["name"], v["industry_focus"], v["founded_date"]),
        )
        venture_ids.append(cur.fetchone()[0])

    # ------------------------------------------------------------------
    # Companies — ~65-70 per venture
    # ------------------------------------------------------------------
    company_rows: list[dict] = []
    for idx, vid in enumerate(venture_ids):
        n_companies = random.randint(63, 72)
        used_domains: set[str] = set()
        for _ in range(n_companies):
            domain = fake.domain_name()
            while domain in used_domains:
                domain = fake.domain_name()
            used_domains.add(domain)

            cur.execute(
                "INSERT INTO companies (venture_id, name, domain, industry, employee_count, country) "
                "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
                (
                    vid,
                    fake.company(),
                    domain,
                    random.choice(VENTURES[idx]["industries"]),
                    random.choice([10, 25, 50, 100, 200, 500, 1000, 2500]),
                    random.choice(COUNTRIES),
                ),
            )
            company_rows.append({"id": cur.fetchone()[0], "venture_id": vid, "domain": domain, "venture_idx": idx})

    # ------------------------------------------------------------------
    # Contacts — 2-3 per company (~500 total)
    # ------------------------------------------------------------------
    contact_rows: list[dict] = []
    for comp in company_rows:
        n_contacts = random.randint(2, 3)
        for _ in range(n_contacts):
            first = fake.first_name()
            last = fake.last_name()
            email = f"{first.lower()}.{last.lower()}@{comp['domain']}"
            role, seniority = random.choice(ROLES)
            source = random.choices(SOURCES, weights=SOURCE_WEIGHTS, k=1)[0]

            cur.execute(
                "INSERT INTO contacts (company_id, venture_id, first_name, last_name, email, role, seniority, source) "
                "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) RETURNING id",
                (comp["id"], comp["venture_id"], first, last, email, role, seniority, source),
            )
            contact_rows.append({
                "id": cur.fetchone()[0],
                "venture_id": comp["venture_id"],
                "venture_idx": comp["venture_idx"],
                "source": source,
                "seniority": seniority,
                "company_employee_count": None,  # filled lazily if needed
            })

    # ------------------------------------------------------------------
    # Leads — ~60% of contacts become leads (~300)
    # ------------------------------------------------------------------
    lead_rows: list[dict] = []
    for contact in contact_rows:
        if random.random() > 0.60:
            continue

        status = random.choices(LEAD_STATUSES, weights=LEAD_STATUS_WEIGHTS, k=1)[0]
        created_at = _random_date(one_year_ago, now - timedelta(days=7))

        cur.execute(
            "INSERT INTO leads (contact_id, venture_id, status, source, created_at, updated_at) "
            "VALUES (%s, %s, %s, %s, %s, %s) RETURNING id",
            (
                contact["id"],
                contact["venture_id"],
                status,
                contact["source"],
                created_at,
                created_at + timedelta(days=random.randint(0, 30)),
            ),
        )
        lead_rows.append({
            "id": cur.fetchone()[0],
            "contact_id": contact["id"],
            "venture_id": contact["venture_id"],
            "venture_idx": contact["venture_idx"],
            "status": status,
            "created_at": created_at,
        })

    # ------------------------------------------------------------------
    # Deals — only for qualified / won / lost leads
    # ------------------------------------------------------------------
    for lead in lead_rows:
        if lead["status"] not in DEAL_STAGES:
            continue

        stage = random.choice(DEAL_STAGES[lead["status"]])
        value = round(random.uniform(5_000, 150_000), 2)
        probability = STAGE_PROBABILITY[stage]
        expected_close = lead["created_at"] + timedelta(days=random.randint(30, 120))
        closed_at = (
            lead["created_at"] + timedelta(days=random.randint(14, 90))
            if stage in ("closed_won", "closed_lost")
            else None
        )

        cur.execute(
            "INSERT INTO deals (lead_id, venture_id, stage, value, probability, expected_close_date, closed_at, created_at, updated_at) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)",
            (
                lead["id"],
                lead["venture_id"],
                stage,
                value,
                probability,
                expected_close.date(),
                closed_at,
                lead["created_at"],
                lead["created_at"] + timedelta(days=random.randint(1, 30)),
            ),
        )

    # ------------------------------------------------------------------
    # Activities — 2-5 per lead
    # ------------------------------------------------------------------
    for lead in lead_rows:
        n_activities = random.randint(2, 5)
        for i in range(n_activities):
            activity_type = random.choices(ACTIVITY_TYPES, weights=ACTIVITY_TYPE_WEIGHTS, k=1)[0]
            activity_date = lead["created_at"] + timedelta(days=random.randint(1, 60) + i)
            if activity_date > now:
                activity_date = now - timedelta(hours=random.randint(1, 48))

            cur.execute(
                "INSERT INTO activities (contact_id, lead_id, venture_id, type, notes, created_at) "
                "VALUES (%s, %s, %s, %s, %s, %s)",
                (
                    lead["contact_id"],
                    lead["id"],
                    lead["venture_id"],
                    activity_type,
                    fake.sentence(nb_words=8),
                    activity_date,
                ),
            )

    # ------------------------------------------------------------------
    # Lead scores — simple initial scoring
    # ------------------------------------------------------------------
    for lead in lead_rows:
        # Industry match: check if venture focus keyword appears
        industry_score = random.choice([0, 15, 25])
        # Company size bucket
        size_score = random.choice([10, 15, 20, 25])
        # Seniority
        seniority_map = {"C-level": 25, "VP": 20, "Director": 15, "Manager": 10, "IC": 5}
        seniority_score = seniority_map.get(
            random.choice(["C-level", "VP", "Director", "Manager", "IC"]), 5
        )
        # Activity recency
        activity_score = random.choice([0, 5, 10, 15, 20, 25])

        total = min(industry_score + size_score + seniority_score + activity_score, 100)
        factors = {
            "industry_match": industry_score,
            "company_size": size_score,
            "seniority": seniority_score,
            "activity_recency": activity_score,
        }

        cur.execute(
            "INSERT INTO lead_scores (lead_id, venture_id, score, factors, scored_at) "
            "VALUES (%s, %s, %s, %s, %s)",
            (
                lead["id"],
                lead["venture_id"],
                total,
                psycopg2.extras.Json(factors),
                lead["created_at"] + timedelta(days=1),
            ),
        )

    conn.commit()
    cur.close()
    conn.close()

    print(f"Seeded: {len(venture_ids)} ventures, {len(company_rows)} companies, "
          f"{len(contact_rows)} contacts, {len(lead_rows)} leads")


if __name__ == "__main__":
    seed()
