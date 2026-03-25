# Venture Launch Data Stack - Project Spec

## Context
This is a portfolio project demonstrating the ability to build reusable data infrastructure for a venture studio launching multiple companies. It mirrors the Data Lead role at Bifrost Studios: centralised ETL pipelines, CRM architecture, GTM dashboards, lead scoring, and automation workflows — all designed as plug-and-play systems for 0→1 ventures.

The goal is a working prototype on GitHub that shows SQL proficiency, ETL pipeline design, CRM data modelling, dashboard architecture, and automation — tied together with a clear README.

## Architecture Overview

```
[Data Sources] → [ETL Pipeline] → [PostgreSQL] → [Streamlit Dashboard]
                                        ↓
                              [Automation / Alerts]
```

## Components to Build

### 1. PostgreSQL Database Schema (`/db/`)
Design a normalised CRM + GTM schema for a generic 0→1 SaaS venture:
- `companies` — firmographic data (name, domain, industry, size, country)
- `contacts` — people linked to companies (name, email, role, source)
- `leads` — pipeline entries with status (new, contacted, qualified, won, lost)
- `activities` — touchpoints (email sent, demo booked, call, etc.)
- `deals` — revenue opportunities with stage, value, probability
- `lead_scores` — computed scoring table with qualification logic
- `ventures` — parent table to support multi-venture portfolio view

Include a seed script (`seed.py`) that generates realistic synthetic data for 3 fictional ventures, ~200 companies, ~500 contacts, ~300 leads.

### 2. ETL Pipeline (`/etl/`)
Python-based Extract-Transform-Load pipeline:
- **Extract:** Pull company data from a public API (e.g. clearbit alternative, or scrape from a public directory via requests/BeautifulSoup). If no good free API, use CSV ingestion as the extraction layer.
- **Transform:** Clean, deduplicate, enrich with derived fields (company size bucket, industry classification). Implement a lead scoring function based on configurable rules (e.g. industry match + company size + role seniority = score).
- **Load:** Insert into PostgreSQL via psycopg2 or SQLAlchemy.
- Make it idempotent (upsert logic, not blind inserts).

### 3. SQL Analytics (`/sql/`)
A set of standalone `.sql` files that demonstrate proficiency:
- `pipeline_velocity.sql` — average time from lead creation to deal close, by venture
- `conversion_funnel.sql` — lead → qualified → deal → won conversion rates
- `attribution.sql` — leads by source channel with conversion rates
- `portfolio_overview.sql` — cross-venture KPI summary (leads, pipeline value, win rate)
- `lead_scoring_refresh.sql` — materialized view or INSERT that recomputes scores

### 4. Streamlit Dashboard (`/app/`)
A Streamlit app with 4 views:
- **Portfolio Overview:** KPIs across all ventures (total leads, pipeline value, win rate, avg deal size)
- **Pipeline Funnel:** Visual funnel from lead → qualified → deal → won, filterable by venture
- **Lead Scoring:** Table of top-scored leads with drill-down to activity history
- **Attribution:** Bar chart of leads and conversions by source channel

Use plotly for charts. Connect directly to PostgreSQL.

### 5. Automation (`/automation/`)
A Python script (`alerts.py`) that:
- Queries for leads that scored above threshold but have no activity in 48h
- Queries for deals stuck in a stage for more than 7 days
- Outputs a structured alert (JSON or formatted Slack-style message)
- Designed to be triggered by cron or n8n webhook

### 6. Documentation
- `README.md` — architecture diagram (Mermaid), setup instructions, what each component does, and a "Why this project" section that connects it to the venture studio use case
- Each subfolder gets a brief `README.md` explaining its contents

## Tech Stack
- Python 3.11+
- PostgreSQL 15+
- psycopg2 / SQLAlchemy
- Streamlit
- Plotly
- Docker Compose (PostgreSQL + app)

## Delivery Priority
1. Database schema + seed script (proves SQL + data modelling)
2. SQL analytics files (proves SQL proficiency directly)
3. ETL pipeline (proves Python + pipeline architecture)
4. Streamlit dashboard (proves visualisation + end-to-end)
5. Automation alerts (proves workflow thinking)
6. README + documentation (ties it together)

## What This Demonstrates to Bifrost
| Job Requirement | Project Component |
|---|---|
| Strong SQL fundamentals | Schema design + 5 standalone SQL analytics files |
| ETL/ELT pipelines | Python ETL with upsert logic |
| AI-native approach | Lead scoring with configurable rules, extensible for ML |
| CRM architecture, scoring, routing | Full CRM schema with lead_scores and qualification logic |
| Reusable dashboards for GTM, product, finance | Streamlit dashboard with 4 views |
| Automation workflows | Alert system for stale leads and stuck deals |
| Plug-and-play for new ventures | Multi-venture schema, seed script for instant setup |
| Translate commercial needs into data models | Schema designed around GTM funnel, not abstract data |
