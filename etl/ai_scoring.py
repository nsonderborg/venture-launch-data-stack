"""AI-powered venture relevancy scoring using a local Ollama LLM.

Adds a qualitative "Strategic Fit" layer on top of the rule-based
scoring engine. For each lead, the LLM evaluates how well the
prospect aligns with the venture's value proposition and returns
a 0-100 score with a one-sentence rationale.

Requires Ollama running locally: https://ollama.com
Default model: llama3.2 (fast, good at structured output)

Usage:
    python -m etl.ai_scoring                     # score all unscored leads
    python -m etl.ai_scoring --venture-id 1      # score leads for one venture
    python -m etl.ai_scoring --rescore           # re-score all leads
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timezone

import psycopg2.extras
import requests

from etl.config import get_db_connection

OLLAMA_URL = "http://localhost:11434/api/generate"
MODEL = "llama3.2"


def _build_prompt(
    venture_name: str,
    venture_focus: str,
    company_name: str,
    company_industry: str,
    employee_count: int | None,
    contact_role: str,
    contact_seniority: str,
    lead_source: str,
) -> str:
    """Build the LLM prompt for a single lead evaluation."""
    return f"""You are a venture studio analyst evaluating whether a sales lead is a strong strategic fit for one of our portfolio companies.

VENTURE: {venture_name}
VENTURE FOCUS: {venture_focus}

LEAD PROFILE:
- Company: {company_name}
- Industry: {company_industry or 'Unknown'}
- Employee count: {employee_count or 'Unknown'}
- Contact role: {contact_role or 'Unknown'}
- Contact seniority: {contact_seniority or 'Unknown'}
- Lead source: {lead_source or 'Unknown'}

Rate the strategic fit of this lead for the venture on a scale of 0-100.
Consider: industry alignment, company size fit for SaaS, decision-maker seniority, and likelihood to convert.

Respond ONLY with valid JSON in this exact format, no other text:
{{"score": <0-100>, "reason": "<one sentence explaining why>"}}"""


def _parse_response(text: str) -> tuple[int, str]:
    """Extract score and reason from LLM response."""
    # Find JSON in the response
    match = re.search(r'\{[^}]+\}', text)
    if not match:
        raise ValueError(f"No JSON found in response: {text[:200]}")

    data = json.loads(match.group())
    score = int(data["score"])
    score = max(0, min(100, score))
    reason = str(data.get("reason", ""))
    return score, reason


def _call_ollama(prompt: str) -> str:
    """Send a prompt to Ollama and return the response text."""
    resp = requests.post(
        OLLAMA_URL,
        json={"model": MODEL, "prompt": prompt, "stream": False},
        timeout=60,
    )
    resp.raise_for_status()
    return resp.json()["response"]


def score_lead_with_ai(
    venture_name: str,
    venture_focus: str,
    company_name: str,
    company_industry: str | None,
    employee_count: int | None,
    contact_role: str | None,
    contact_seniority: str | None,
    lead_source: str | None,
) -> tuple[int, str]:
    """Score a single lead using the local LLM. Returns (score, reason)."""
    prompt = _build_prompt(
        venture_name, venture_focus, company_name,
        company_industry, employee_count, contact_role,
        contact_seniority, lead_source,
    )
    raw = _call_ollama(prompt)
    return _parse_response(raw)


def fetch_leads_for_scoring(
    conn, venture_id: int | None = None, rescore: bool = False,
) -> list[dict]:
    """Fetch leads that need AI scoring."""
    cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    where_clauses = []
    params: list = []

    if not rescore:
        where_clauses.append("ls.ai_score IS NULL")
    if venture_id:
        where_clauses.append("l.venture_id = %s")
        params.append(venture_id)

    where = ("WHERE " + " AND ".join(where_clauses)) if where_clauses else ""

    cur.execute(f"""
        SELECT
            l.id            AS lead_id,
            l.venture_id,
            v.name          AS venture_name,
            v.industry_focus,
            co.name         AS company_name,
            co.industry     AS company_industry,
            co.employee_count,
            c.role          AS contact_role,
            c.seniority     AS contact_seniority,
            l.source        AS lead_source
        FROM
            leads l
            JOIN lead_scores ls ON ls.lead_id = l.id
            JOIN contacts c    ON l.contact_id = c.id
            JOIN ventures v    ON l.venture_id = v.id
            LEFT JOIN companies co ON c.company_id = co.id
        {where}
        ORDER BY ls.score DESC
    """, params)

    rows = cur.fetchall()
    cur.close()
    return rows


def save_ai_score(conn, lead_id: int, ai_score: int, ai_reason: str) -> None:
    """Update the lead_scores row with AI scoring results."""
    cur = conn.cursor()
    cur.execute(
        "UPDATE lead_scores SET ai_score = %s, ai_reason = %s WHERE lead_id = %s",
        (ai_score, ai_reason, lead_id),
    )
    conn.commit()
    cur.close()


def run_ai_scoring(venture_id: int | None = None, rescore: bool = False) -> int:
    """Score all eligible leads with the LLM. Returns count of leads scored."""
    conn = get_db_connection()
    leads = fetch_leads_for_scoring(conn, venture_id, rescore)

    if not leads:
        print("No leads to score.")
        conn.close()
        return 0

    print(f"Scoring {len(leads)} leads with {MODEL} via Ollama ...")
    scored = 0

    for i, lead in enumerate(leads, 1):
        try:
            ai_score, ai_reason = score_lead_with_ai(
                venture_name=lead["venture_name"],
                venture_focus=lead["industry_focus"],
                company_name=lead["company_name"] or "Unknown Company",
                company_industry=lead["company_industry"],
                employee_count=lead["employee_count"],
                contact_role=lead["contact_role"],
                contact_seniority=lead["contact_seniority"],
                lead_source=lead["lead_source"],
            )
            save_ai_score(conn, lead["lead_id"], ai_score, ai_reason)
            scored += 1
            print(f"  [{i}/{len(leads)}] Lead {lead['lead_id']}: "
                  f"AI score={ai_score} — {ai_reason[:80]}")
        except (requests.RequestException, ValueError, json.JSONDecodeError) as e:
            print(f"  [{i}/{len(leads)}] Lead {lead['lead_id']}: FAILED — {e}",
                  file=sys.stderr)

    conn.close()
    print(f"\nDone. {scored}/{len(leads)} leads scored.")
    return scored


def main() -> None:
    parser = argparse.ArgumentParser(description="AI-powered lead scoring via Ollama")
    parser.add_argument("--venture-id", type=int, help="Score leads for a specific venture")
    parser.add_argument("--rescore", action="store_true", help="Re-score leads that already have AI scores")
    args = parser.parse_args()

    run_ai_scoring(venture_id=args.venture_id, rescore=args.rescore)


if __name__ == "__main__":
    main()
