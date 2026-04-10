-- Conversion rates at each funnel stage, per venture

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
        {{ ref('stg_leads') }} l
        JOIN {{ ref('stg_ventures') }} v ON l.venture_id = v.venture_id
    GROUP BY
        v.venture_id, v.name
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
    overall_win_rate DESC
