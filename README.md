# Venture Launch Data Stack

A plug-and-play data infrastructure prototype for venture studios launching multiple companies simultaneously. Designed to demonstrate how centralised data systems can reduce time-to-launch and enable portfolio-wide analytics visibility from day zero.

## Why This Project

Venture studios launching 50-100 companies per year face a specific data challenge: each new venture needs CRM, pipeline tracking, lead scoring, GTM dashboards, and automation — but building these from scratch every time is unsustainable. This project prototypes a reusable data stack that any new venture can plug into on day one.

## Architecture

```mermaid
graph LR
    A[Data Sources] --> B[ETL Pipeline]
    B --> C[(PostgreSQL)]
    C --> D[SQL Analytics]
    C --> E[Streamlit Dashboard]
    C --> F[Automation Alerts]

    subgraph "Data Layer"
        C
    end

    subgraph "Analytics Layer"
        D
        E
    end

    subgraph "Automation Layer"
        F
    end
```

## Components

| Component | What It Does | Key Skills Demonstrated |
|---|---|---|
| **Database Schema** | Multi-venture CRM with companies, contacts, leads, deals, activities, and computed lead scores | SQL, data modelling, normalisation |
| **ETL Pipeline** | Python-based Extract-Transform-Load with idempotent upsert logic | Python, ETL architecture, data quality |
| **SQL Analytics** | Standalone queries for pipeline velocity, conversion funnels, attribution, and portfolio KPIs | SQL proficiency, business logic |
| **Streamlit Dashboard** | 4-view dashboard: portfolio overview, pipeline funnel, lead scoring, attribution | Data visualisation, end-to-end delivery |
| **Automation Alerts** | Detection of stale leads and stuck deals with structured alerting | Workflow automation, operational logic |

## Quick Start

```bash
# Clone and start
git clone https://github.com/nsonderborg/venture-launch-data-stack.git
cd venture-launch-data-stack
docker-compose up -d

# Setup database
psql -h localhost -U postgres -d venture_stack -f db/schema.sql
python db/seed.py

# Launch dashboard
streamlit run app/dashboard.py
```

## Tech Stack

Python 3.11+ · PostgreSQL 15+ · SQLAlchemy · Streamlit · Plotly · Docker Compose

## Author

Nikolas Nogueira Sønderborg — [LinkedIn](https://www.linkedin.com/in/nikolas-sonderborg/) · [GitHub](https://github.com/nsonderborg)
