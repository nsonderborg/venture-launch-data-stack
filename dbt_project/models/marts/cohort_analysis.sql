-- Monthly cohort analysis: tracks win rate and revenue trends over time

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
        COALESCE(SUM(d.deal_value) FILTER (WHERE d.stage = 'closed_won'), 0)
                                                            AS revenue
    FROM
        {{ ref('stg_leads') }} l
        JOIN {{ ref('stg_ventures') }} v ON l.venture_id = v.venture_id
        LEFT JOIN {{ ref('stg_deals') }} d ON d.lead_id = l.lead_id
    GROUP BY
        v.venture_id, v.name, DATE_TRUNC('month', l.created_at)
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
    venture, cohort_month
