"""Configurable lead scoring engine.

Scores each lead 0-100 based on four weighted factors:
  - industry_match:   company industry aligns with venture focus
  - company_size:     mid-market companies are highest value for SaaS
  - role_seniority:   senior contacts convert better
  - activity_recency: recent engagement signals buying intent
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from etl.config import SCORING_WEIGHTS, get_db_connection

# ---------------------------------------------------------------------------
# Seniority scoring map
# ---------------------------------------------------------------------------
SENIORITY_SCORES: dict[str, int] = {
    "C-level": 25,
    "VP": 20,
    "Director": 15,
    "Manager": 10,
    "IC": 5,
}


def _score_industry_match(company_industry: str | None, venture_focus: str | None) -> int:
    """Full weight if the company industry overlaps with the venture's focus."""
    if not company_industry or not venture_focus:
        return 0
    focus_keyword = venture_focus.split()[0].lower()
    if focus_keyword in company_industry.lower():
        return SCORING_WEIGHTS["industry_match"]
    return 0


def _score_company_size(employee_count: int | None) -> int:
    """Mid-market (51-200) scores highest; very small and very large score less."""
    max_pts = SCORING_WEIGHTS["company_size"]
    if employee_count is None:
        return 0
    if 51 <= employee_count <= 200:
        return max_pts
    if 201 <= employee_count <= 1000:
        return int(max_pts * 0.8)
    if 10 <= employee_count <= 50:
        return int(max_pts * 0.6)
    if employee_count > 1000:
        return int(max_pts * 0.4)
    return int(max_pts * 0.2)


def _score_seniority(seniority: str | None) -> int:
    """Higher seniority → higher score."""
    if not seniority:
        return 5
    return SENIORITY_SCORES.get(seniority, 5)


def _score_activity_recency(latest_activity: datetime | None) -> int:
    """Recent activity is a strong buying signal."""
    max_pts = SCORING_WEIGHTS["activity_recency"]
    if latest_activity is None:
        return 0
    now = datetime.now(timezone.utc)
    days_ago = (now - latest_activity).days
    if days_ago <= 7:
        return max_pts
    if days_ago <= 30:
        return max_pts // 2
    return max_pts // 4


def score_lead(
    company_industry: str | None,
    venture_focus: str | None,
    employee_count: int | None,
    seniority: str | None,
    latest_activity: datetime | None,
) -> tuple[int, dict[str, int]]:
    """Score a single lead and return (total, factor_breakdown)."""
    factors = {
        "industry_match": _score_industry_match(company_industry, venture_focus),
        "company_size": _score_company_size(employee_count),
        "seniority": _score_seniority(seniority),
        "activity_recency": _score_activity_recency(latest_activity),
    }
    total = min(sum(factors.values()), 100)
    return total, factors


def score_all_leads() -> list[tuple[int, int, int, dict[str, int]]]:
    """Fetch all leads from the database, score them, and return results.

    Returns a list of (lead_id, venture_id, score, factors) tuples.
    """
    conn = get_db_connection()
    cur = conn.cursor()

    cur.execute("""
        SELECT
            l.id            AS lead_id,
            l.venture_id,
            co.industry,
            v.industry_focus,
            co.employee_count,
            c.seniority,
            MAX(a.created_at) AS latest_activity
        FROM
            leads l
            JOIN contacts c     ON l.contact_id = c.id
            JOIN ventures v     ON l.venture_id = v.id
            LEFT JOIN companies co ON c.company_id = co.id
            LEFT JOIN activities a ON a.lead_id = l.id
        GROUP BY
            l.id, l.venture_id, co.industry, v.industry_focus,
            co.employee_count, c.seniority
    """)

    results = []
    for row in cur.fetchall():
        lead_id, venture_id, industry, focus, emp_count, seniority, latest_act = row
        total, factors = score_lead(industry, focus, emp_count, seniority, latest_act)
        results.append((lead_id, venture_id, total, factors))

    cur.close()
    conn.close()
    return results
