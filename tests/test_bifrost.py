"""Bifrost data warehouse tests.

Validates European number format parsing and schema integrity
for the Bifrost star schema tables.
"""

from __future__ import annotations

import pytest

from etl.bifrost_loader import parse_eur, parse_pct, parse_ratio, parse_int


# ---------------------------------------------------------------------------
# European number format parsing
# ---------------------------------------------------------------------------

class TestParseEur:
    def test_simple(self):
        assert parse_eur("1.338 EUR") == 1338.0

    def test_large_number(self):
        assert parse_eur("155.734 EUR") == 155734.0

    def test_with_decimals(self):
        assert parse_eur("12,50 EUR") == 12.5

    def test_millions(self):
        assert parse_eur("1.029.309 EUR") == 1029309.0

    def test_negative(self):
        assert parse_eur("-820 EUR") == -820.0

    def test_zero(self):
        assert parse_eur("0 EUR") == 0.0

    def test_empty(self):
        assert parse_eur("") is None

    def test_none(self):
        assert parse_eur(None) is None


class TestParsePct:
    def test_simple(self):
        assert parse_pct("72,17%") == 72.17

    def test_with_plus(self):
        assert parse_pct("+13,8%") == 13.8

    def test_integer_pct(self):
        assert parse_pct("100,00%") == 100.0

    def test_small(self):
        assert parse_pct("3,12%") == 3.12

    def test_empty(self):
        assert parse_pct("") is None


class TestParseRatio:
    def test_simple(self):
        assert parse_ratio("4,2x") == 4.2

    def test_large(self):
        assert parse_ratio("17,1x") == 17.1

    def test_zero(self):
        assert parse_ratio("0,0x") == 0.0

    def test_empty(self):
        assert parse_ratio("") is None


class TestParseInt:
    def test_simple(self):
        assert parse_int("108.365") == 108365

    def test_no_separator(self):
        assert parse_int("296") == 296

    def test_empty(self):
        assert parse_int("") is None


# ---------------------------------------------------------------------------
# Schema integrity — Bifrost tables (requires DB)
# ---------------------------------------------------------------------------

BF_TABLES = [
    "bf_ventures", "bf_dates", "bf_channels", "bf_plans",
    "bf_finance", "bf_gtm", "bf_product",
]


@pytest.mark.parametrize("table", BF_TABLES)
def test_bf_table_exists(cursor, table: str):
    cursor.execute(
        "SELECT EXISTS ("
        "  SELECT 1 FROM information_schema.tables "
        "  WHERE table_schema = 'public' AND table_name = %s"
        ")",
        (table,),
    )
    assert cursor.fetchone()["exists"], f"Table {table} missing"


def test_bf_seven_ventures(cursor):
    cursor.execute("SELECT COUNT(*) AS cnt FROM bf_ventures")
    assert cursor.fetchone()["cnt"] == 7


def test_bf_twelve_months(cursor):
    cursor.execute("SELECT COUNT(*) AS cnt FROM bf_dates")
    assert cursor.fetchone()["cnt"] == 12


def test_bf_finance_fk_integrity(cursor):
    cursor.execute("""
        SELECT COUNT(*) AS orphans
        FROM bf_finance f
        LEFT JOIN bf_ventures v ON f.venture_id = v.venture_id
        WHERE v.venture_id IS NULL
    """)
    assert cursor.fetchone()["orphans"] == 0


def test_bf_gtm_fk_integrity(cursor):
    cursor.execute("""
        SELECT COUNT(*) AS orphans
        FROM bf_gtm g
        LEFT JOIN bf_channels c ON g.channel_id = c.channel_id
        WHERE c.channel_id IS NULL
    """)
    assert cursor.fetchone()["orphans"] == 0


def test_bf_mrr_positive(cursor):
    """MRR should never be negative."""
    cursor.execute("SELECT COUNT(*) AS cnt FROM bf_finance WHERE mrr_eur < 0")
    assert cursor.fetchone()["cnt"] == 0


def test_bf_gross_margin_in_range(cursor):
    cursor.execute("""
        SELECT COUNT(*) AS cnt FROM bf_finance
        WHERE gross_margin_pct < 0 OR gross_margin_pct > 100
    """)
    assert cursor.fetchone()["cnt"] == 0
