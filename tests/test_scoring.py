"""Lead scoring determinism tests.

Verifies that the scoring engine produces consistent, predictable
results for known inputs — ensuring the model behaves as documented.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from etl.scoring import (
    score_lead,
    _score_industry_match,
    _score_company_size,
    _score_seniority,
    _score_activity_recency,
)


# ---------------------------------------------------------------------------
# Individual factor tests
# ---------------------------------------------------------------------------

class TestIndustryMatch:
    def test_match_gives_full_weight(self):
        assert _score_industry_match("Developer Tools", "Developer Tools") == 25

    def test_partial_keyword_match(self):
        """Focus keyword is the first word of venture focus."""
        assert _score_industry_match("Cloud Developer Platform", "Developer Tools") == 25

    def test_no_match_gives_zero(self):
        assert _score_industry_match("Healthcare", "Developer Tools") == 0

    def test_none_industry_gives_zero(self):
        assert _score_industry_match(None, "Developer Tools") == 0

    def test_none_focus_gives_zero(self):
        assert _score_industry_match("Software", None) == 0


class TestCompanySize:
    def test_midmarket_scores_max(self):
        assert _score_company_size(100) == 25

    def test_upper_midmarket(self):
        assert _score_company_size(500) == 20  # 80% of 25

    def test_small_company(self):
        assert _score_company_size(30) == 15  # 60% of 25

    def test_enterprise(self):
        assert _score_company_size(5000) == 10  # 40% of 25

    def test_tiny_company(self):
        assert _score_company_size(5) == 5  # 20% of 25

    def test_none_gives_zero(self):
        assert _score_company_size(None) == 0


class TestSeniority:
    def test_c_level(self):
        assert _score_seniority("C-level") == 25

    def test_vp(self):
        assert _score_seniority("VP") == 20

    def test_director(self):
        assert _score_seniority("Director") == 15

    def test_manager(self):
        assert _score_seniority("Manager") == 10

    def test_ic(self):
        assert _score_seniority("IC") == 5

    def test_unknown_defaults_to_5(self):
        assert _score_seniority("Intern") == 5

    def test_none_defaults_to_5(self):
        assert _score_seniority(None) == 5


class TestActivityRecency:
    def test_recent_activity(self):
        recent = datetime.now(timezone.utc) - timedelta(days=2)
        assert _score_activity_recency(recent) == 25

    def test_within_30_days(self):
        mid = datetime.now(timezone.utc) - timedelta(days=15)
        assert _score_activity_recency(mid) == 12

    def test_old_activity(self):
        old = datetime.now(timezone.utc) - timedelta(days=60)
        assert _score_activity_recency(old) == 6

    def test_no_activity(self):
        assert _score_activity_recency(None) == 0


# ---------------------------------------------------------------------------
# Composite scoring
# ---------------------------------------------------------------------------

class TestScoreLead:
    def test_perfect_score(self):
        """Ideal lead: matching industry, mid-market, C-level, recent activity."""
        recent = datetime.now(timezone.utc) - timedelta(days=1)
        total, factors = score_lead("Developer Tools", "Developer Tools", 100, "C-level", recent)
        assert total == 100
        assert factors["industry_match"] == 25
        assert factors["company_size"] == 25
        assert factors["seniority"] == 25
        assert factors["activity_recency"] == 25

    def test_minimum_score(self):
        """Worst-case lead: no match, no data."""
        total, factors = score_lead(None, None, None, None, None)
        assert total == 5  # seniority defaults to 5
        assert factors["industry_match"] == 0
        assert factors["activity_recency"] == 0

    def test_determinism(self):
        """Same inputs always produce the same output."""
        ts = datetime(2025, 1, 1, tzinfo=timezone.utc)
        results = [
            score_lead("Software", "Software Engineering", 150, "VP", ts)
            for _ in range(10)
        ]
        assert all(r == results[0] for r in results)

    def test_score_capped_at_100(self):
        """Total score never exceeds 100."""
        recent = datetime.now(timezone.utc) - timedelta(hours=1)
        total, _ = score_lead("Developer Tools", "Developer Tools", 100, "C-level", recent)
        assert total <= 100
