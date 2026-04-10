"""Load Bifrost Studios data warehouse CSVs into PostgreSQL.

Handles European number formatting:
  - "1.338 EUR" → 1338.0  (dots as thousands separators)
  - "72,17%"    → 72.17   (commas as decimal separators)
  - "+13,8%"    → 13.8    (leading sign + percent)
  - "4,2x"      → 4.2     (ratio suffix)

Usage:
    python -m etl.bifrost_loader                     # load all tables
    python -m etl.bifrost_loader --table bf_finance  # load one table
"""

from __future__ import annotations

import argparse
import csv
import re
from pathlib import Path

import psycopg2
import psycopg2.extras

from etl.config import get_db_connection

DATA_DIR = Path(__file__).resolve().parent.parent / "data"

# Map short names to CSV filenames
CSV_FILES = {
    "bf_ventures": "dim_ventures",
    "bf_dates": "dim_date",
    "bf_channels": "dim_channels",
    "bf_plans": "dim_plans",
    "bf_finance": "fact_finance",
    "bf_gtm": "fact_gtm",
    "bf_product": "fact_product",
}


def _find_csv(short_name: str) -> Path:
    """Find the Bifrost CSV file matching the short name."""
    for f in DATA_DIR.iterdir():
        if short_name in f.name and f.suffix == ".csv":
            return f
    raise FileNotFoundError(f"No CSV found for '{short_name}' in {DATA_DIR}")


def parse_eur(value: str) -> float | None:
    """Parse European-formatted currency: '1.338 EUR' → 1338.0"""
    if not value or value.strip() == "":
        return None
    v = value.strip().replace(" EUR", "").replace("EUR", "")
    # European: dots are thousands, commas are decimals
    v = v.replace(".", "").replace(",", ".")
    return float(v)


def parse_pct(value: str) -> float | None:
    """Parse European-formatted percentage: '72,17%' or '+13,8%' → 72.17 or 13.8"""
    if not value or value.strip() == "":
        return None
    v = value.strip().replace("%", "").replace("+", "")
    v = v.replace(",", ".")
    return float(v)


def parse_ratio(value: str) -> float | None:
    """Parse ratio format: '4,2x' → 4.2"""
    if not value or value.strip() == "":
        return None
    v = value.strip().replace("x", "").replace(",", ".")
    return float(v)


def parse_int(value: str) -> int | None:
    """Parse integer, handling European thousands separators."""
    if not value or value.strip() == "":
        return None
    v = value.strip().replace(".", "")
    return int(v)


def parse_bool(value: str) -> bool:
    return value.strip().upper() == "TRUE"


def _read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as fh:
        return list(csv.DictReader(fh))


# ---------------------------------------------------------------------------
# Table-specific loaders
# ---------------------------------------------------------------------------

def load_ventures(conn, rows: list[dict]) -> int:
    cur = conn.cursor()
    for r in rows:
        cur.execute("""
            INSERT INTO bf_ventures (venture_id, name, stage, sector, hq_city,
                                     headcount, founded_month, bifrost_equity_pct, business_model)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (venture_id) DO UPDATE SET
                name = EXCLUDED.name, stage = EXCLUDED.stage, sector = EXCLUDED.sector,
                hq_city = EXCLUDED.hq_city, headcount = EXCLUDED.headcount,
                founded_month = EXCLUDED.founded_month, bifrost_equity_pct = EXCLUDED.bifrost_equity_pct,
                business_model = EXCLUDED.business_model
        """, (
            r["venture_id"], r["name"], r["stage"], r["sector"], r["hq_city"],
            parse_int(r["headcount"]), r["founded_month"] + "-01" if r.get("founded_month") else None,
            parse_pct(r["bifrost_equity_pct"]), r["business_model"],
        ))
    conn.commit()
    cur.close()
    return len(rows)


def load_dates(conn, rows: list[dict]) -> int:
    cur = conn.cursor()
    for r in rows:
        cur.execute("""
            INSERT INTO bf_dates (date_id, month_name, month_num, quarter, year, is_current_month)
            VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (date_id) DO UPDATE SET
                month_name = EXCLUDED.month_name, month_num = EXCLUDED.month_num,
                quarter = EXCLUDED.quarter, year = EXCLUDED.year,
                is_current_month = EXCLUDED.is_current_month
        """, (
            int(r["date_id"]), r["month_name"], int(r["month_num"]),
            r["quarter"], int(r["year"]), parse_bool(r["is_current_month"]),
        ))
    conn.commit()
    cur.close()
    return len(rows)


def load_channels(conn, rows: list[dict]) -> int:
    cur = conn.cursor()
    for r in rows:
        cur.execute("""
            INSERT INTO bf_channels (channel_id, channel_name, channel_type, platform)
            VALUES (%s, %s, %s, %s)
            ON CONFLICT (channel_id) DO UPDATE SET
                channel_name = EXCLUDED.channel_name, channel_type = EXCLUDED.channel_type,
                platform = EXCLUDED.platform
        """, (r["channel_id"], r["channel_name"], r["channel_type"], r["platform"]))
    conn.commit()
    cur.close()
    return len(rows)


def load_plans(conn, rows: list[dict]) -> int:
    cur = conn.cursor()
    for r in rows:
        cur.execute("""
            INSERT INTO bf_plans (plan_id, venture_id, plan_name, price_eur_monthly, billing_type)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (plan_id) DO UPDATE SET
                venture_id = EXCLUDED.venture_id, plan_name = EXCLUDED.plan_name,
                price_eur_monthly = EXCLUDED.price_eur_monthly, billing_type = EXCLUDED.billing_type
        """, (
            r["plan_id"], r["venture_id"], r["plan_name"],
            parse_eur(r["price_eur_monthly"]), r["billing_type"],
        ))
    conn.commit()
    cur.close()
    return len(rows)


def load_finance(conn, rows: list[dict]) -> int:
    cur = conn.cursor()
    for r in rows:
        cur.execute("""
            INSERT INTO bf_finance (
                date_id, venture_id, mrr_eur, arr_eur, new_mrr_eur, expansion_mrr_eur,
                churned_mrr_eur, net_new_mrr_eur, revenue_eur, cogs_eur, gross_profit_eur,
                gross_margin_pct, opex_eur, total_burn_eur, net_burn_eur, cash_balance_eur,
                target_mrr_eur, vs_target_pct, new_customers, churned_customers,
                total_customers, churn_rate_pct
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s
            )
            ON CONFLICT (date_id, venture_id) DO UPDATE SET
                mrr_eur = EXCLUDED.mrr_eur, arr_eur = EXCLUDED.arr_eur,
                new_mrr_eur = EXCLUDED.new_mrr_eur, expansion_mrr_eur = EXCLUDED.expansion_mrr_eur,
                churned_mrr_eur = EXCLUDED.churned_mrr_eur, net_new_mrr_eur = EXCLUDED.net_new_mrr_eur,
                revenue_eur = EXCLUDED.revenue_eur, cogs_eur = EXCLUDED.cogs_eur,
                gross_profit_eur = EXCLUDED.gross_profit_eur, gross_margin_pct = EXCLUDED.gross_margin_pct,
                opex_eur = EXCLUDED.opex_eur, total_burn_eur = EXCLUDED.total_burn_eur,
                net_burn_eur = EXCLUDED.net_burn_eur, cash_balance_eur = EXCLUDED.cash_balance_eur,
                target_mrr_eur = EXCLUDED.target_mrr_eur, vs_target_pct = EXCLUDED.vs_target_pct,
                new_customers = EXCLUDED.new_customers, churned_customers = EXCLUDED.churned_customers,
                total_customers = EXCLUDED.total_customers, churn_rate_pct = EXCLUDED.churn_rate_pct
        """, (
            int(r["date_id"]), r["venture_id"],
            parse_eur(r["mrr_eur"]), parse_eur(r["arr_eur"]),
            parse_eur(r["new_mrr_eur"]), parse_eur(r["expansion_mrr_eur"]),
            parse_eur(r["churned_mrr_eur"]), parse_eur(r["net_new_mrr_eur"]),
            parse_eur(r["revenue_eur"]), parse_eur(r["cogs_eur"]),
            parse_eur(r["gross_profit_eur"]), parse_pct(r["gross_margin_pct"]),
            parse_eur(r["opex_eur"]), parse_eur(r["total_burn_eur"]),
            parse_eur(r["net_burn_eur"]), parse_eur(r["cash_balance_eur"]),
            parse_eur(r["target_mrr_eur"]), parse_pct(r["vs_target_pct"]),
            parse_int(r["new_customers"]), parse_int(r["churned_customers"]),
            parse_int(r["total_customers"]), parse_pct(r["churn_rate_pct"]),
        ))
    conn.commit()
    cur.close()
    return len(rows)


def load_gtm(conn, rows: list[dict]) -> int:
    cur = conn.cursor()
    for r in rows:
        cur.execute("""
            INSERT INTO bf_gtm (
                date_id, venture_id, channel_id, spend_eur, impressions, clicks,
                leads_generated, mqls, sqls, deals_created, deals_won, deals_lost,
                cpl_eur, cac_eur, ltv_eur, ltv_cac_ratio, pipeline_value_eur, win_rate_pct
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s
            )
            ON CONFLICT (date_id, venture_id, channel_id) DO UPDATE SET
                spend_eur = EXCLUDED.spend_eur, impressions = EXCLUDED.impressions,
                clicks = EXCLUDED.clicks, leads_generated = EXCLUDED.leads_generated,
                mqls = EXCLUDED.mqls, sqls = EXCLUDED.sqls,
                deals_created = EXCLUDED.deals_created, deals_won = EXCLUDED.deals_won,
                deals_lost = EXCLUDED.deals_lost, cpl_eur = EXCLUDED.cpl_eur,
                cac_eur = EXCLUDED.cac_eur, ltv_eur = EXCLUDED.ltv_eur,
                ltv_cac_ratio = EXCLUDED.ltv_cac_ratio,
                pipeline_value_eur = EXCLUDED.pipeline_value_eur,
                win_rate_pct = EXCLUDED.win_rate_pct
        """, (
            int(r["date_id"]), r["venture_id"], r["channel_id"],
            parse_eur(r["spend_eur"]), parse_int(r["impressions"]),
            parse_int(r["clicks"]), parse_int(r["leads_generated"]),
            parse_int(r["mqls"]), parse_int(r["sqls"]),
            parse_int(r["deals_created"]), parse_int(r["deals_won"]),
            parse_int(r["deals_lost"]), parse_eur(r["cpl_eur"]),
            parse_eur(r["cac_eur"]), parse_eur(r["ltv_eur"]),
            parse_ratio(r["ltv_cac_ratio"]), parse_eur(r["pipeline_value_eur"]),
            parse_pct(r["win_rate_pct"]),
        ))
    conn.commit()
    cur.close()
    return len(rows)


def load_product(conn, rows: list[dict]) -> int:
    cur = conn.cursor()
    for r in rows:
        cur.execute("""
            INSERT INTO bf_product (
                date_id, venture_id, total_customers, new_customers, churned_customers,
                churn_rate_pct, retention_rate_pct, total_users, mau, dau, dau_mau_ratio,
                activation_rate_pct, feature_adoption_pct, avg_sessions_per_user,
                avg_session_dur_min, nps_score, support_tickets
            ) VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s
            )
            ON CONFLICT (date_id, venture_id) DO UPDATE SET
                total_customers = EXCLUDED.total_customers,
                new_customers = EXCLUDED.new_customers,
                churned_customers = EXCLUDED.churned_customers,
                churn_rate_pct = EXCLUDED.churn_rate_pct,
                retention_rate_pct = EXCLUDED.retention_rate_pct,
                total_users = EXCLUDED.total_users, mau = EXCLUDED.mau, dau = EXCLUDED.dau,
                dau_mau_ratio = EXCLUDED.dau_mau_ratio,
                activation_rate_pct = EXCLUDED.activation_rate_pct,
                feature_adoption_pct = EXCLUDED.feature_adoption_pct,
                avg_sessions_per_user = EXCLUDED.avg_sessions_per_user,
                avg_session_dur_min = EXCLUDED.avg_session_dur_min,
                nps_score = EXCLUDED.nps_score,
                support_tickets = EXCLUDED.support_tickets
        """, (
            int(r["date_id"]), r["venture_id"],
            parse_int(r["total_customers"]), parse_int(r["new_customers"]),
            parse_int(r["churned_customers"]), parse_pct(r["churn_rate_pct"]),
            parse_pct(r["retention_rate_pct"]), parse_int(r["total_users"]),
            parse_int(r["mau"]), parse_int(r["dau"]),
            parse_pct(r["dau_mau_ratio"]),  # stored as 0.34 not 34%
            parse_pct(r["activation_rate_pct"]), parse_pct(r["feature_adoption_pct"]),
            parse_pct(r["avg_sessions_per_user"]), parse_pct(r["avg_session_dur_min"]),
            parse_int(r["nps_score"]), parse_int(r["support_tickets"]),
        ))
    conn.commit()
    cur.close()
    return len(rows)


# Table name → loader function
LOADERS = {
    "bf_ventures": ("dim_ventures", load_ventures),
    "bf_dates": ("dim_date", load_dates),
    "bf_channels": ("dim_channels", load_channels),
    "bf_plans": ("dim_plans", load_plans),
    "bf_finance": ("fact_finance", load_finance),
    "bf_gtm": ("fact_gtm", load_gtm),
    "bf_product": ("fact_product", load_product),
}

# Load order: dimensions first, then facts
LOAD_ORDER = [
    "bf_ventures", "bf_dates", "bf_channels", "bf_plans",
    "bf_finance", "bf_gtm", "bf_product",
]


def load_all(table: str | None = None) -> None:
    """Load all Bifrost CSVs (or a single table) into PostgreSQL."""
    conn = get_db_connection()
    tables = [table] if table else LOAD_ORDER

    for tbl in tables:
        csv_name, loader = LOADERS[tbl]
        csv_path = _find_csv(csv_name)
        rows = _read_csv(csv_path)
        count = loader(conn, rows)
        print(f"  {tbl}: {count} rows loaded from {csv_path.name}")

    conn.close()
    print("Bifrost data load complete.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Load Bifrost data warehouse CSVs")
    parser.add_argument("--table", choices=LOAD_ORDER, help="Load a single table")
    args = parser.parse_args()

    load_all(table=args.table)


if __name__ == "__main__":
    main()
