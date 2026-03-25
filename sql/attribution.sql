-- Source Attribution Report
-- ========================
-- Business question: Which lead sources produce the most volume and best conversion?
--
-- Breaks down leads by source channel, showing total count, how many
-- reached qualified or won status, and the conversion rate.
-- Helps allocate GTM budget to the highest-performing channels.
--
-- Run with: psql -h localhost -U postgres -d venture_stack -f sql/attribution.sql

SELECT
    v.name                                                  AS venture,
    l.source,
    COUNT(*)                                                AS total_leads,
    COUNT(*) FILTER (WHERE l.status IN ('qualified', 'won'))
                                                            AS qualified_or_won,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE l.status IN ('qualified', 'won'))
        / NULLIF(COUNT(*), 0), 1
    )                                                       AS conversion_rate_pct,
    COALESCE(SUM(d.value) FILTER (WHERE d.stage = 'closed_won'), 0)
                                                            AS revenue_from_source
FROM
    leads l
    JOIN ventures v ON l.venture_id = v.id
    LEFT JOIN deals d ON d.lead_id = l.id
GROUP BY
    v.id, v.name, l.source
ORDER BY
    v.name, conversion_rate_pct DESC;
