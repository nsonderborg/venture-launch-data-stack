-- Executive KPI summary across all ventures with portfolio rollup

SELECT
    v.name                                                  AS venture,
    COUNT(DISTINCT l.lead_id)                               AS total_leads,
    COUNT(DISTINCT l.lead_id) FILTER (WHERE l.status = 'won')
                                                            AS won_leads,
    ROUND(
        100.0 * COUNT(DISTINCT l.lead_id) FILTER (WHERE l.status = 'won')
        / NULLIF(COUNT(DISTINCT l.lead_id), 0), 1
    )                                                       AS win_rate_pct,
    COUNT(DISTINCT d.deal_id)                               AS total_deals,
    COALESCE(SUM(d.deal_value) FILTER (
        WHERE d.stage NOT IN ('closed_won', 'closed_lost')
    ), 0)                                                   AS open_pipeline_value,
    COALESCE(SUM(d.deal_value) FILTER (WHERE d.stage = 'closed_won'), 0)
                                                            AS closed_won_revenue,
    ROUND(AVG(d.deal_value) FILTER (WHERE d.stage = 'closed_won'), 2)
                                                            AS avg_won_deal_size
FROM
    {{ ref('stg_leads') }} l
    JOIN {{ ref('stg_ventures') }} v ON l.venture_id = v.venture_id
    LEFT JOIN {{ ref('stg_deals') }} d ON d.lead_id = l.lead_id
GROUP BY
    v.venture_id, v.name
ORDER BY
    v.name
