-- Source attribution: volume, conversion, and revenue by lead source channel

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
    COALESCE(SUM(d.deal_value) FILTER (WHERE d.stage = 'closed_won'), 0)
                                                            AS revenue_from_source
FROM
    {{ ref('stg_leads') }} l
    JOIN {{ ref('stg_ventures') }} v ON l.venture_id = v.venture_id
    LEFT JOIN {{ ref('stg_deals') }} d ON d.lead_id = l.lead_id
GROUP BY
    v.venture_id, v.name, l.source
ORDER BY
    v.name, conversion_rate_pct DESC
