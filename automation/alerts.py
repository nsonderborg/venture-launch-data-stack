"""Automated alert system for stale leads and stuck deals.

Detects:
  1. High-score leads with no activity in the last 48 hours
  2. Deals stuck in an open stage for more than 7 days

Outputs structured JSON to stdout — designed to be piped to a webhook
or triggered by cron / n8n.

Usage:
    python -m automation.alerts
"""

from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone

import psycopg2
import psycopg2.extras
from dotenv import load_dotenv

load_dotenv()


def get_connection() -> psycopg2.extensions.connection:
    """Connect to PostgreSQL using environment variables."""
    return psycopg2.connect(
        host=os.getenv("POSTGRES_HOST", "localhost"),
        port=int(os.getenv("POSTGRES_PORT", "5432")),
        dbname=os.getenv("POSTGRES_DB", "venture_stack"),
        user=os.getenv("POSTGRES_USER", "postgres"),
        password=os.getenv("POSTGRES_PASSWORD", "postgres"),
    )


def find_stale_leads(
    conn,
    threshold_score: int = 60,
    stale_hours: int = 48,
) -> list[dict]:
    """Find high-score leads with no recent activity.

    A lead is "stale" if it scored above *threshold_score* and its most
    recent activity is older than *stale_hours* (or it has no activities).
    """
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute(
        """
        SELECT
            l.id            AS lead_id,
            c.first_name || ' ' || c.last_name AS contact_name,
            c.email,
            v.name          AS venture,
            ls.score,
            l.status,
            MAX(a.created_at) AS last_activity_at
        FROM
            lead_scores ls
            JOIN leads l      ON ls.lead_id = l.id
            JOIN contacts c   ON l.contact_id = c.id
            JOIN ventures v   ON l.venture_id = v.id
            LEFT JOIN activities a ON a.lead_id = l.id
        WHERE
            ls.score >= %s
            AND l.status NOT IN ('won', 'lost')
        GROUP BY
            l.id, c.first_name, c.last_name, c.email, v.name, ls.score, l.status
        HAVING
            MAX(a.created_at) IS NULL
            OR MAX(a.created_at) < NOW() - INTERVAL '%s hours'
        ORDER BY
            ls.score DESC
        """,
        (threshold_score, stale_hours),
    )
    rows = cur.fetchall()
    cur.close()

    # Serialise datetimes
    for row in rows:
        if row["last_activity_at"]:
            row["last_activity_at"] = row["last_activity_at"].isoformat()
    return rows


def find_stuck_deals(conn, stuck_days: int = 7) -> list[dict]:
    """Find open deals that haven't been updated in *stuck_days*."""
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
    cur.execute(
        """
        SELECT
            d.id            AS deal_id,
            v.name          AS venture,
            d.stage,
            d.value,
            c.first_name || ' ' || c.last_name AS contact_name,
            c.email,
            d.updated_at,
            EXTRACT(EPOCH FROM (NOW() - d.updated_at)) / 86400 AS days_stuck
        FROM
            deals d
            JOIN leads l      ON d.lead_id = l.id
            JOIN contacts c   ON l.contact_id = c.id
            JOIN ventures v   ON d.venture_id = v.id
        WHERE
            d.stage NOT IN ('closed_won', 'closed_lost')
            AND d.updated_at < NOW() - INTERVAL '%s days'
        ORDER BY
            days_stuck DESC
        """,
        (stuck_days,),
    )
    rows = cur.fetchall()
    cur.close()

    for row in rows:
        row["updated_at"] = row["updated_at"].isoformat()
        row["days_stuck"] = round(float(row["days_stuck"]), 1)
        row["value"] = float(row["value"]) if row["value"] else 0
    return rows


def format_alerts(stale_leads: list[dict], stuck_deals: list[dict]) -> dict:
    """Build a structured alert payload."""
    return {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "summary": f"{len(stale_leads)} stale lead(s), {len(stuck_deals)} stuck deal(s)",
        "stale_leads": stale_leads,
        "stuck_deals": stuck_deals,
    }


def format_slack_message(alerts: dict) -> str:
    """Format alerts as a human-readable Slack-style message."""
    lines = [
        f"*GTM Alert Report* — {alerts['generated_at'][:10]}",
        f"_{alerts['summary']}_",
        "",
    ]

    if alerts["stale_leads"]:
        lines.append("*Stale Leads (high score, no recent activity):*")
        for lead in alerts["stale_leads"]:
            lines.append(
                f"  • {lead['contact_name']} ({lead['venture']}) — "
                f"score {lead['score']}, last activity: {lead.get('last_activity_at', 'never')}"
            )
        lines.append("")

    if alerts["stuck_deals"]:
        lines.append("*Stuck Deals (open stage, no updates):*")
        for deal in alerts["stuck_deals"]:
            lines.append(
                f"  • {deal['contact_name']} ({deal['venture']}) — "
                f"stage: {deal['stage']}, value: ${deal['value']:,.0f}, "
                f"stuck {deal['days_stuck']} days"
            )
        lines.append("")

    if not alerts["stale_leads"] and not alerts["stuck_deals"]:
        lines.append("All clear — no alerts today.")

    return "\n".join(lines)


def main() -> None:
    """Run alert checks and output results."""
    conn = get_connection()

    stale = find_stale_leads(conn)
    stuck = find_stuck_deals(conn)
    conn.close()

    alerts = format_alerts(stale, stuck)

    # Print JSON for machine consumption
    print(json.dumps(alerts, indent=2))

    # Print human-readable summary to stderr
    print("\n" + format_slack_message(alerts), file=sys.stderr)


if __name__ == "__main__":
    main()
