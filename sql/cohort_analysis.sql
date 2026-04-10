-- Cohort Analysis Report
-- ======================
-- Business question: Is our GTM machine improving over time?
--
-- Groups leads by the month they were created and tracks conversion
-- rates per cohort. A rising win rate across cohorts signals an
-- improving sales process; a declining rate flags GTM issues early.
--
-- Run with: psql -h localhost -U postgres -d venture_stack -f sql/cohort_analysis.sql

WITH cohorts AS (
    SELECT
        v.name                                              AS venture,
        DATE_TRUNC('month', l.created_at)::DATE             AS cohort_month,
        COUNT(*)                                            AS total_leads,
        COUNT(*) FILTER (WHERE l.status IN ('contacted', 'qualified', 'won', 'lost'))
                                                            AS contacted,
        COUNT(*) FILTER (WHERE l.status IN ('qualified', 'won'))
                                                            AS qualified,
        COUNT(*) FILTER (WHERE l.status = 'won')            AS won,
        COALESCE(SUM(d.value) FILTER (WHERE d.stage = 'closed_won'), 0)
                                                            AS revenue
    FROM
        leads l
        JOIN ventures v ON l.venture_id = v.id
        LEFT JOIN deals d ON d.lead_id = l.id
    GROUP BY
        v.id, v.name, DATE_TRUNC('month', l.created_at)
)
SELECT
    venture,
    cohort_month,
    total_leads,
    contacted,
    qualified,
    won,
    ROUND(100.0 * won / NULLIF(total_leads, 0), 1)         AS win_rate_pct,
    ROUND(100.0 * qualified / NULLIF(contacted, 0), 1)     AS qual_rate_pct,
    revenue,
    ROUND(revenue / NULLIF(won, 0), 2)                     AS avg_won_deal_value
FROM
    cohorts
ORDER BY
    venture, cohort_month;
