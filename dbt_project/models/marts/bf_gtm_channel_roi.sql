-- Bifrost GTM Channel ROI — which channels deliver best unit economics?

SELECT
    v.name              AS venture,
    ch.channel_name,
    ch.channel_type,
    SUM(g.spend_eur)    AS total_spend,
    SUM(g.leads_generated) AS total_leads,
    SUM(g.mqls)         AS total_mqls,
    SUM(g.sqls)         AS total_sqls,
    SUM(g.deals_won)    AS total_won,
    ROUND(AVG(g.cac_eur), 0) AS avg_cac,
    ROUND(AVG(g.ltv_eur), 0) AS avg_ltv,
    ROUND(AVG(g.ltv_cac_ratio), 1) AS avg_ltv_cac,
    SUM(g.pipeline_value_eur) AS total_pipeline,
    ROUND(
        100.0 * SUM(g.deals_won) / NULLIF(SUM(g.deals_created), 0), 1
    )                   AS win_rate_pct,
    ROUND(
        100.0 * SUM(g.mqls) / NULLIF(SUM(g.leads_generated), 0), 1
    )                   AS lead_to_mql_pct
FROM {{ ref('stg_bf_gtm') }} g
JOIN {{ ref('stg_bf_ventures') }} v ON g.venture_id = v.venture_id
JOIN {{ ref('stg_bf_channels') }} ch ON g.channel_id = ch.channel_id
GROUP BY v.name, ch.channel_name, ch.channel_type
ORDER BY v.name, avg_ltv_cac DESC NULLS LAST
