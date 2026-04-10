-- Average days from lead creation to deal close, per venture

SELECT
    v.name                                          AS venture,
    COUNT(d.deal_id)                                AS closed_deals,
    ROUND(AVG(
        EXTRACT(EPOCH FROM (d.closed_at - l.created_at)) / 86400
    ), 1)                                           AS avg_days_to_close,
    ROUND(MIN(
        EXTRACT(EPOCH FROM (d.closed_at - l.created_at)) / 86400
    ), 1)                                           AS fastest_close_days,
    ROUND(MAX(
        EXTRACT(EPOCH FROM (d.closed_at - l.created_at)) / 86400
    ), 1)                                           AS slowest_close_days,
    ROUND(AVG(d.deal_value), 2)                     AS avg_deal_value
FROM
    {{ ref('stg_deals') }} d
    JOIN {{ ref('stg_leads') }} l    ON d.lead_id = l.lead_id
    JOIN {{ ref('stg_ventures') }} v ON d.venture_id = v.venture_id
WHERE
    d.stage = 'closed_won'
    AND d.closed_at IS NOT NULL
GROUP BY
    v.venture_id, v.name
ORDER BY
    avg_days_to_close
