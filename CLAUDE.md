# CLAUDE.md

## Project Overview
Venture Launch Data Stack — a plug-and-play data infrastructure prototype for venture studios launching multiple companies. Built as a portfolio project demonstrating SQL, ETL, CRM architecture, GTM dashboards, and automation.

## Repo Structure
```
venture-launch-data-stack/
├── db/
│   ├── schema.sql          # PostgreSQL schema (companies, contacts, leads, deals, activities, lead_scores, ventures)
│   ├── seed.py             # Generate synthetic data for 3 ventures, ~200 companies, ~500 contacts, ~300 leads
│   └── README.md
├── etl/
│   ├── pipeline.py         # Extract → Transform → Load with upsert logic
│   ├── scoring.py          # Configurable lead scoring rules
│   ├── ai_scoring.py       # Ollama LLM-based venture relevancy scoring
│   ├── bifrost_loader.py   # Load Bifrost star schema CSVs (EU number parsing)
│   ├── config.py           # DB connection, scoring weights, source config
│   └── README.md
├── sql/
│   ├── pipeline_velocity.sql
│   ├── conversion_funnel.sql
│   ├── attribution.sql
│   ├── portfolio_overview.sql
│   ├── lead_scoring_refresh.sql
│   ├── cohort_analysis.sql     # Monthly cohort win rate + revenue trends
│   └── README.md
├── dbt_project/
│   ├── dbt_project.yml         # dbt config
│   ├── profiles.yml            # Connection profiles (env var driven)
│   └── models/
│       ├── staging/            # Source definitions + staging views (stg_*)
│       └── marts/              # Analytics models (portfolio, funnel, velocity, attribution, cohort)
├── app/
│   ├── dashboard.py            # Streamlit app with 5 views (added Cohort Analysis)
│   └── README.md
├── tests/
│   ├── conftest.py             # Shared DB fixtures
│   ├── test_schema.py          # Schema constraint validation
│   ├── test_scoring.py         # Scoring determinism + factor tests
│   └── test_etl.py             # Transform logic + SQL smoke tests
├── automation/
│   ├── alerts.py               # Stale lead + stuck deal detection
│   └── README.md
├── docker-compose.yml          # PostgreSQL + Streamlit
├── requirements.txt
├── .env.example
├── CLAUDE.md
└── README.md
```

## Tech Stack & Conventions
- **Python 3.11+** — use type hints, f-strings, pathlib for paths
- **PostgreSQL 15+** — all SQL in raw `.sql` files, no ORM for the analytics queries (the point is to demonstrate SQL)
- **SQLAlchemy** — use only for ETL inserts/upserts, not for analytics
- **psycopg2** — for direct query execution in dashboard and automation
- **Streamlit** — single-file dashboard app, use `st.cache_data` for query caching
- **Plotly** — for all charts (funnel, bar, line, KPI cards)
- **dbt** — analytics engineering layer with staging views, mart tables, source tests, and lineage
- **Ollama** — local LLM (llama3.2) for AI-powered venture relevancy scoring
- **pytest** — data quality tests (schema constraints, scoring determinism, ETL idempotency)
- **Docker Compose** — PostgreSQL service + app service
- **No ORM for schema** — write raw DDL in `schema.sql`

## Key Design Principles
1. **Multi-venture from day one** — every table has a `venture_id` FK. All queries support filtering by venture or aggregating across the portfolio.
2. **Idempotent ETL** — pipeline uses `INSERT ... ON CONFLICT DO UPDATE` (upsert). Running it twice produces the same result.
3. **Configurable scoring** — lead scoring weights live in `config.py`, not hardcoded in SQL. Score computation happens in Python, results stored in `lead_scores` table.
4. **SQL-first analytics** — the `/sql/` folder contains standalone, well-commented queries that can be run independently. Each file starts with a comment block explaining what it does and what business question it answers.
5. **Realistic synthetic data** — seed script uses Faker with controlled randomness. Ventures should feel like real SaaS companies with plausible names, industries, and funnel metrics.

## Build Order
Follow this sequence — each step is independently demonstrable:
1. `db/schema.sql` → `db/seed.py` (get a populated database)
2. `sql/*.sql` (prove SQL proficiency, can be tested against seeded data)
3. `etl/pipeline.py` + `etl/scoring.py` (prove Python ETL)
4. `dbt_project/` (prove modern analytics engineering — staging, marts, source tests)
5. `tests/` (prove data quality discipline — schema, scoring, ETL tests)
6. `app/dashboard.py` (prove end-to-end visualisation, 5 tabs incl. cohort analysis)
7. `automation/alerts.py` (prove workflow automation)
8. `README.md` with Mermaid architecture diagram

## Style Notes
- Keep code lean and readable — this is a portfolio piece, not production software
- Comment business logic, not obvious code
- SQL files: uppercase keywords, lowercase identifiers, one clause per line
- Python: black formatting, docstrings on public functions
- No unnecessary abstractions — flat is better than nested

## Environment Variables (.env)
```
POSTGRES_HOST=localhost
POSTGRES_PORT=5432
POSTGRES_DB=venture_stack
POSTGRES_USER=postgres
POSTGRES_PASSWORD=postgres
```

## Commands
```bash
# Start infrastructure
docker-compose up -d

# Create schema and seed data
psql -h localhost -U postgres -d venture_stack -f db/schema.sql
python db/seed.py

# Run ETL pipeline
python etl/pipeline.py

# Run SQL analytics (example)
psql -h localhost -U postgres -d venture_stack -f sql/portfolio_overview.sql

# Launch dashboard
streamlit run app/dashboard.py

# Run automation alerts
python automation/alerts.py

# Load Bifrost data warehouse
python -m etl.bifrost_loader

# Run AI scoring (requires Ollama running locally)
python -m etl.ai_scoring
python -m etl.ai_scoring --venture-id 1    # single venture
python -m etl.ai_scoring --rescore         # re-score all

# Run dbt models
cd dbt_project && dbt run --profiles-dir .

# Run dbt tests (source + schema validation)
cd dbt_project && dbt test --profiles-dir .

# Run pytest data quality tests
pytest tests/ -v
```
