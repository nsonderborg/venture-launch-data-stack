"""ETL pipeline tests.

Verifies that transformation logic is correct and that the pipeline
is idempotent — running it twice produces the same result.
"""

from __future__ import annotations

from etl.pipeline import transform_companies, transform_contacts


# ---------------------------------------------------------------------------
# Transform: companies
# ---------------------------------------------------------------------------

class TestTransformCompanies:
    def test_strips_and_lowercases_domain(self):
        raw = [{"venture_id": "1", "name": "Acme", "domain": "  ACME.COM  ",
                "industry": "Tech", "employee_count": "50", "country": "US"}]
        result = transform_companies(raw)
        assert result[0]["domain"] == "acme.com"

    def test_deduplicates_by_domain(self):
        raw = [
            {"venture_id": "1", "name": "Acme", "domain": "acme.com",
             "industry": "Tech", "employee_count": "50", "country": "US"},
            {"venture_id": "1", "name": "Acme Inc", "domain": "acme.com",
             "industry": "Tech", "employee_count": "100", "country": "US"},
        ]
        result = transform_companies(raw)
        assert len(result) == 1

    def test_skips_empty_domain(self):
        raw = [{"venture_id": "1", "name": "NoSite", "domain": "",
                "industry": "Tech", "employee_count": "10", "country": "US"}]
        result = transform_companies(raw)
        assert len(result) == 0

    def test_handles_invalid_employee_count(self):
        raw = [{"venture_id": "1", "name": "Acme", "domain": "acme.com",
                "industry": "Tech", "employee_count": "not-a-number", "country": "US"}]
        result = transform_companies(raw)
        assert result[0]["employee_count"] is None

    def test_parses_valid_employee_count(self):
        raw = [{"venture_id": "1", "name": "Acme", "domain": "acme.com",
                "industry": "Tech", "employee_count": "250", "country": "US"}]
        result = transform_companies(raw)
        assert result[0]["employee_count"] == 250

    def test_idempotent_transform(self):
        """Transforming the same input twice yields identical output."""
        raw = [
            {"venture_id": "1", "name": "Acme", "domain": "acme.com",
             "industry": "Tech", "employee_count": "50", "country": "US"},
            {"venture_id": "1", "name": "Beta", "domain": "beta.io",
             "industry": "SaaS", "employee_count": "200", "country": "UK"},
        ]
        first = transform_companies(raw)
        second = transform_companies(raw)
        assert first == second


# ---------------------------------------------------------------------------
# Transform: contacts
# ---------------------------------------------------------------------------

class TestTransformContacts:
    def test_deduplicates_by_email(self):
        raw = [
            {"venture_id": "1", "company_domain": "acme.com", "first_name": "Jo",
             "last_name": "Doe", "email": "jo@acme.com", "role": "CTO",
             "seniority": "C-level", "source": "website"},
            {"venture_id": "1", "company_domain": "acme.com", "first_name": "Jo",
             "last_name": "Doe", "email": "JO@ACME.COM", "role": "CTO",
             "seniority": "C-level", "source": "linkedin"},
        ]
        result = transform_contacts(raw)
        assert len(result) == 1

    def test_lowercases_email(self):
        raw = [{"venture_id": "1", "company_domain": "acme.com", "first_name": "Jo",
                "last_name": "Doe", "email": "JO@ACME.COM", "role": "CTO",
                "seniority": "C-level", "source": "website"}]
        result = transform_contacts(raw)
        assert result[0]["email"] == "jo@acme.com"

    def test_skips_empty_email(self):
        raw = [{"venture_id": "1", "company_domain": "acme.com", "first_name": "Jo",
                "last_name": "Doe", "email": "", "role": "CTO",
                "seniority": "C-level", "source": "website"}]
        result = transform_contacts(raw)
        assert len(result) == 0

    def test_idempotent_transform(self):
        raw = [
            {"venture_id": "1", "company_domain": "acme.com", "first_name": "Jo",
             "last_name": "Doe", "email": "jo@acme.com", "role": "CTO",
             "seniority": "C-level", "source": "website"},
        ]
        first = transform_contacts(raw)
        second = transform_contacts(raw)
        assert first == second


# ---------------------------------------------------------------------------
# SQL analytics — smoke tests against seeded data
# ---------------------------------------------------------------------------

class TestSQLAnalytics:
    """Run each analytics query and verify it returns sensible results."""

    def test_portfolio_overview_returns_rows(self, cursor):
        cursor.execute("""
            SELECT v.name, COUNT(DISTINCT l.id) AS total_leads
            FROM leads l
            JOIN ventures v ON l.venture_id = v.id
            GROUP BY v.id, v.name
        """)
        rows = cursor.fetchall()
        assert len(rows) >= 3, "Expected at least 3 ventures in portfolio overview"

    def test_funnel_stages_are_monotonic(self, cursor):
        """Each funnel stage count should be <= the previous stage."""
        cursor.execute("""
            SELECT
                COUNT(*) AS total,
                COUNT(*) FILTER (WHERE status IN ('contacted','qualified','won','lost')) AS contacted,
                COUNT(*) FILTER (WHERE status IN ('qualified','won')) AS qualified,
                COUNT(*) FILTER (WHERE status = 'won') AS won
            FROM leads
        """)
        row = cursor.fetchone()
        assert row["total"] >= row["contacted"] >= row["qualified"] >= row["won"]

    def test_pipeline_velocity_positive(self, cursor):
        """Closed deals should have positive days to close."""
        cursor.execute("""
            SELECT
                EXTRACT(EPOCH FROM (d.closed_at - l.created_at)) / 86400 AS days
            FROM deals d
            JOIN leads l ON d.lead_id = l.id
            WHERE d.stage = 'closed_won' AND d.closed_at IS NOT NULL
        """)
        for row in cursor.fetchall():
            assert row["days"] >= 0, "Negative days to close found"
