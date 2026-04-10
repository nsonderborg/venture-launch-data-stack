-- Venture Launch Data Stack — CRM + GTM Schema
-- Normalised schema supporting multi-venture portfolio operations.
-- Run with: psql -h localhost -U postgres -d venture_stack -f db/schema.sql

-- Drop tables in reverse dependency order for idempotent re-runs
DROP TABLE IF EXISTS lead_scores CASCADE;
DROP TABLE IF EXISTS activities CASCADE;
DROP TABLE IF EXISTS deals CASCADE;
DROP TABLE IF EXISTS leads CASCADE;
DROP TABLE IF EXISTS contacts CASCADE;
DROP TABLE IF EXISTS companies CASCADE;
DROP TABLE IF EXISTS ventures CASCADE;


-- Parent table: each venture is a portfolio company
CREATE TABLE ventures (
    id          SERIAL PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    industry_focus VARCHAR(100),
    founded_date DATE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- Firmographic data for target/prospect companies
CREATE TABLE companies (
    id              SERIAL PRIMARY KEY,
    venture_id      INT NOT NULL REFERENCES ventures(id) ON DELETE CASCADE,
    name            VARCHAR(200) NOT NULL,
    domain          VARCHAR(200),
    industry        VARCHAR(100),
    employee_count  INT,
    country         VARCHAR(100),
    created_at      TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (domain, venture_id)
);


-- People linked to companies
CREATE TABLE contacts (
    id          SERIAL PRIMARY KEY,
    company_id  INT REFERENCES companies(id) ON DELETE SET NULL,
    venture_id  INT NOT NULL REFERENCES ventures(id) ON DELETE CASCADE,
    first_name  VARCHAR(100),
    last_name   VARCHAR(100),
    email       VARCHAR(200) NOT NULL,
    role        VARCHAR(100),
    seniority   VARCHAR(50),
    source      VARCHAR(50),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (email, venture_id)
);


-- Pipeline entries tracking each contact's journey
CREATE TABLE leads (
    id          SERIAL PRIMARY KEY,
    contact_id  INT NOT NULL REFERENCES contacts(id) ON DELETE CASCADE,
    venture_id  INT NOT NULL REFERENCES ventures(id) ON DELETE CASCADE,
    status      VARCHAR(20) NOT NULL DEFAULT 'new'
                CHECK (status IN ('new', 'contacted', 'qualified', 'won', 'lost')),
    source      VARCHAR(50),
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- Revenue opportunities tied to qualified leads
CREATE TABLE deals (
    id                  SERIAL PRIMARY KEY,
    lead_id             INT NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
    venture_id          INT NOT NULL REFERENCES ventures(id) ON DELETE CASCADE,
    stage               VARCHAR(30) NOT NULL
                        CHECK (stage IN ('discovery', 'proposal', 'negotiation', 'closed_won', 'closed_lost')),
    value               NUMERIC(12, 2),
    probability         INT CHECK (probability BETWEEN 0 AND 100),
    expected_close_date DATE,
    closed_at           TIMESTAMPTZ,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- Touchpoints / interactions with contacts
CREATE TABLE activities (
    id          SERIAL PRIMARY KEY,
    contact_id  INT REFERENCES contacts(id) ON DELETE SET NULL,
    lead_id     INT REFERENCES leads(id) ON DELETE SET NULL,
    venture_id  INT NOT NULL REFERENCES ventures(id) ON DELETE CASCADE,
    type        VARCHAR(30) NOT NULL
                CHECK (type IN ('email_sent', 'demo_booked', 'call', 'meeting', 'proposal_sent')),
    notes       TEXT,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT NOW()
);


-- Computed lead qualification scores
CREATE TABLE lead_scores (
    id          SERIAL PRIMARY KEY,
    lead_id     INT NOT NULL REFERENCES leads(id) ON DELETE CASCADE,
    venture_id  INT NOT NULL REFERENCES ventures(id) ON DELETE CASCADE,
    score       INT NOT NULL CHECK (score BETWEEN 0 AND 100),
    factors     JSONB NOT NULL DEFAULT '{}',
    ai_score    INT CHECK (ai_score BETWEEN 0 AND 100),
    ai_reason   TEXT,
    scored_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (lead_id)
);


-- =========================================================================
-- Bifrost Studios — Star Schema (Portfolio Financial + GTM + Product)
-- =========================================================================

DROP TABLE IF EXISTS bf_product CASCADE;
DROP TABLE IF EXISTS bf_gtm CASCADE;
DROP TABLE IF EXISTS bf_finance CASCADE;
DROP TABLE IF EXISTS bf_plans CASCADE;
DROP TABLE IF EXISTS bf_channels CASCADE;
DROP TABLE IF EXISTS bf_dates CASCADE;
DROP TABLE IF EXISTS bf_ventures CASCADE;


-- Dimension: ventures in the Bifrost portfolio
CREATE TABLE bf_ventures (
    venture_id      VARCHAR(10) PRIMARY KEY,
    name            VARCHAR(100) NOT NULL,
    stage           VARCHAR(30),
    sector          VARCHAR(50),
    hq_city         VARCHAR(50),
    headcount       INT,
    founded_month   DATE,
    bifrost_equity_pct NUMERIC(5, 2),
    business_model  VARCHAR(30)
);


-- Dimension: date spine (monthly granularity)
CREATE TABLE bf_dates (
    date_id             INT PRIMARY KEY,
    month_name          VARCHAR(20) NOT NULL,
    month_num           INT NOT NULL,
    quarter             VARCHAR(5) NOT NULL,
    year                INT NOT NULL,
    is_current_month    BOOLEAN NOT NULL DEFAULT FALSE
);


-- Dimension: marketing / acquisition channels
CREATE TABLE bf_channels (
    channel_id      VARCHAR(10) PRIMARY KEY,
    channel_name    VARCHAR(50) NOT NULL,
    channel_type    VARCHAR(20) NOT NULL,
    platform        VARCHAR(30)
);


-- Dimension: product plans per venture
CREATE TABLE bf_plans (
    plan_id         VARCHAR(10) PRIMARY KEY,
    venture_id      VARCHAR(10) NOT NULL REFERENCES bf_ventures(venture_id) ON DELETE CASCADE,
    plan_name       VARCHAR(50) NOT NULL,
    price_eur_monthly NUMERIC(10, 2),
    billing_type    VARCHAR(20)
);


-- Fact: monthly financial metrics per venture
CREATE TABLE bf_finance (
    id                  SERIAL PRIMARY KEY,
    date_id             INT NOT NULL REFERENCES bf_dates(date_id),
    venture_id          VARCHAR(10) NOT NULL REFERENCES bf_ventures(venture_id),
    mrr_eur             NUMERIC(12, 2),
    arr_eur             NUMERIC(12, 2),
    new_mrr_eur         NUMERIC(12, 2),
    expansion_mrr_eur   NUMERIC(12, 2),
    churned_mrr_eur     NUMERIC(12, 2),
    net_new_mrr_eur     NUMERIC(12, 2),
    revenue_eur         NUMERIC(12, 2),
    cogs_eur            NUMERIC(12, 2),
    gross_profit_eur    NUMERIC(12, 2),
    gross_margin_pct    NUMERIC(6, 2),
    opex_eur            NUMERIC(12, 2),
    total_burn_eur      NUMERIC(12, 2),
    net_burn_eur        NUMERIC(12, 2),
    cash_balance_eur    NUMERIC(14, 2),
    target_mrr_eur      NUMERIC(12, 2),
    vs_target_pct       NUMERIC(8, 2),
    new_customers       INT,
    churned_customers   INT,
    total_customers     INT,
    churn_rate_pct      NUMERIC(6, 2),

    UNIQUE (date_id, venture_id)
);


-- Fact: monthly GTM metrics per venture per channel
CREATE TABLE bf_gtm (
    id                  SERIAL PRIMARY KEY,
    date_id             INT NOT NULL REFERENCES bf_dates(date_id),
    venture_id          VARCHAR(10) NOT NULL REFERENCES bf_ventures(venture_id),
    channel_id          VARCHAR(10) NOT NULL REFERENCES bf_channels(channel_id),
    spend_eur           NUMERIC(12, 2),
    impressions         INT,
    clicks              INT,
    leads_generated     INT,
    mqls                INT,
    sqls                INT,
    deals_created       INT,
    deals_won           INT,
    deals_lost          INT,
    cpl_eur             NUMERIC(10, 2),
    cac_eur             NUMERIC(10, 2),
    ltv_eur             NUMERIC(10, 2),
    ltv_cac_ratio       NUMERIC(6, 2),
    pipeline_value_eur  NUMERIC(14, 2),
    win_rate_pct        NUMERIC(6, 2),

    UNIQUE (date_id, venture_id, channel_id)
);


-- Fact: monthly product metrics per venture
CREATE TABLE bf_product (
    id                      SERIAL PRIMARY KEY,
    date_id                 INT NOT NULL REFERENCES bf_dates(date_id),
    venture_id              VARCHAR(10) NOT NULL REFERENCES bf_ventures(venture_id),
    total_customers         INT,
    new_customers           INT,
    churned_customers       INT,
    churn_rate_pct          NUMERIC(6, 2),
    retention_rate_pct      NUMERIC(6, 2),
    total_users             INT,
    mau                     INT,
    dau                     INT,
    dau_mau_ratio           NUMERIC(4, 2),
    activation_rate_pct     NUMERIC(6, 2),
    feature_adoption_pct    NUMERIC(6, 2),
    avg_sessions_per_user   NUMERIC(4, 1),
    avg_session_dur_min     NUMERIC(6, 1),
    nps_score               INT,
    support_tickets         INT,

    UNIQUE (date_id, venture_id)
);


-- Indexes for query performance — CRM tables
CREATE INDEX idx_companies_venture_id   ON companies(venture_id);
CREATE INDEX idx_contacts_venture_id    ON contacts(venture_id);
CREATE INDEX idx_contacts_company_id    ON contacts(company_id);
CREATE INDEX idx_leads_venture_id       ON leads(venture_id);
CREATE INDEX idx_leads_status           ON leads(status);
CREATE INDEX idx_leads_contact_id       ON leads(contact_id);
CREATE INDEX idx_deals_venture_id       ON deals(venture_id);
CREATE INDEX idx_deals_stage            ON deals(stage);
CREATE INDEX idx_deals_lead_id          ON deals(lead_id);
CREATE INDEX idx_activities_venture_id  ON activities(venture_id);
CREATE INDEX idx_activities_lead_id     ON activities(lead_id);
CREATE INDEX idx_activities_created_at  ON activities(created_at);
CREATE INDEX idx_lead_scores_lead_id    ON lead_scores(lead_id);
CREATE INDEX idx_lead_scores_venture_id ON lead_scores(venture_id);

-- Indexes for query performance — Bifrost tables
CREATE INDEX idx_bf_plans_venture       ON bf_plans(venture_id);
CREATE INDEX idx_bf_finance_date        ON bf_finance(date_id);
CREATE INDEX idx_bf_finance_venture     ON bf_finance(venture_id);
CREATE INDEX idx_bf_gtm_date            ON bf_gtm(date_id);
CREATE INDEX idx_bf_gtm_venture         ON bf_gtm(venture_id);
CREATE INDEX idx_bf_gtm_channel         ON bf_gtm(channel_id);
CREATE INDEX idx_bf_product_date        ON bf_product(date_id);
CREATE INDEX idx_bf_product_venture     ON bf_product(venture_id);
