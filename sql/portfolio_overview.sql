-- Portfolio Overview Report
-- ========================
-- Business question: What is the executive KPI summary across all ventures?
--
-- Provides a single-query view of each venture's key metrics plus a
-- portfolio-wide totals row. Designed for leadership and investor updates.
--
-- Run with: psql -h localhost -U postgres -d venture_stack -f sql/portfolio_overview.sql

SELECT
    COALESCE(v.name, '*** PORTFOLIO TOTAL')                 AS venture,
    COUNT(DISTINCT l.id)                                    AS total_leads,
    COUNT(DISTINCT l.id) FILTER (WHERE l.status = 'won')    AS won_leads,
    ROUND(
        100.0 * COUNT(DISTINCT l.id) FILTER (WHERE l.status = 'won')
        / NULLIF(COUNT(DISTINCT l.id), 0), 1
    )                                                       AS win_rate_pct,
    COUNT(DISTINCT d.id)                                    AS total_deals,
    COALESCE(SUM(d.value) FILTER (
        WHERE d.stage NOT IN ('closed_won', 'closed_lost')
    ), 0)                                                   AS open_pipeline_value,
    COALESCE(SUM(d.value) FILTER (WHERE d.stage = 'closed_won'), 0)
                                                            AS closed_won_revenue,
    ROUND(AVG(d.value) FILTER (WHERE d.stage = 'closed_won'), 2)
                                                            AS avg_won_deal_size
FROM
    leads l
    JOIN ventures v ON l.venture_id = v.id
    LEFT JOIN deals d ON d.lead_id = l.id
GROUP BY
    ROLLUP(v.id, v.name)
HAVING
    -- ROLLUP produces extra grouping rows; keep only per-venture and grand total
    (v.id IS NOT NULL AND v.name IS NOT NULL)
    OR (v.id IS NULL AND v.name IS NULL)
ORDER BY
    v.name NULLS LAST;
