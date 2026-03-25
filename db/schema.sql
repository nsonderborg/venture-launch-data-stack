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
    scored_at   TIMESTAMPTZ NOT NULL DEFAULT NOW(),

    UNIQUE (lead_id)
);


-- Indexes for query performance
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
