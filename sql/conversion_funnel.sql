-- Conversion Funnel Report
-- ========================
-- Business question: What are the conversion rates at each stage of the funnel?
--
-- Computes the number of leads at each status and the conversion rate
-- from one stage to the next, per venture and portfolio-wide.
-- Helps identify where prospects drop off.
--
-- Run with: psql -h localhost -U postgres -d venture_stack -f sql/conversion_funnel.sql

WITH funnel AS (
    SELECT
        v.name                                              AS venture,
        COUNT(*)                                            AS total_leads,
        COUNT(*) FILTER (WHERE l.status IN ('contacted', 'qualified', 'won', 'lost'))
                                                            AS contacted,
        COUNT(*) FILTER (WHERE l.status IN ('qualified', 'won'))
                                                            AS qualified,
        COUNT(*) FILTER (WHERE l.status = 'won')            AS won,
        COUNT(*) FILTER (WHERE l.status = 'lost')           AS lost
    FROM
        leads l
        JOIN ventures v ON l.venture_id = v.id
    GROUP BY
        v.id, v.name
)
SELECT
    venture,
    total_leads,
    contacted,
    ROUND(100.0 * contacted / NULLIF(total_leads, 0), 1)   AS pct_contacted,
    qualified,
    ROUND(100.0 * qualified / NULLIF(contacted, 0), 1)     AS pct_qualified,
    won,
    ROUND(100.0 * won / NULLIF(qualified, 0), 1)           AS pct_won,
    lost,
    ROUND(100.0 * won / NULLIF(total_leads, 0), 1)         AS overall_win_rate
FROM
    funnel
ORDER BY
    overall_win_rate DESC;
