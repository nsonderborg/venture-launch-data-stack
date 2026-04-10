-- Bifrost Portfolio Health Scorecard
-- Combines financial, GTM, and product signals into a single venture-level view

SELECT
    v.venture_id,
    v.name,
    v.stage,
    v.sector,
    v.business_model,

    -- Latest financials
    f.mrr_eur,
    f.arr_eur,
    f.gross_margin_pct,
    f.net_burn_eur,
    f.cash_balance_eur,
    f.churn_rate_pct      AS financial_churn_pct,
    f.vs_target_pct,

    -- Runway estimate (months of cash at current burn)
    CASE
        WHEN f.net_burn_eur > 0 THEN NULL  -- profitable, no burn
        WHEN f.net_burn_eur = 0 THEN NULL
        ELSE ROUND(f.cash_balance_eur / ABS(f.net_burn_eur), 1)
    END                   AS runway_months,

    -- Latest product
    p.mau,
    p.dau,
    p.dau_mau_ratio,
    p.activation_rate_pct,
    p.nps_score,
    p.retention_rate_pct,

    -- GTM totals (latest month, all channels)
    g.total_leads,
    g.total_mqls,
    g.total_sqls,
    g.total_won,
    g.avg_cac,
    g.avg_ltv,
    g.avg_ltv_cac_ratio

FROM {{ ref('stg_bf_ventures') }} v

LEFT JOIN {{ ref('stg_bf_finance') }} f
    ON v.venture_id = f.venture_id
    AND f.date_id = (SELECT MAX(date_id) FROM {{ ref('stg_bf_finance') }})

LEFT JOIN {{ ref('stg_bf_product') }} p
    ON v.venture_id = p.venture_id
    AND p.date_id = (SELECT MAX(date_id) FROM {{ ref('stg_bf_product') }})

LEFT JOIN (
    SELECT
        venture_id,
        SUM(leads_generated) AS total_leads,
        SUM(mqls) AS total_mqls,
        SUM(sqls) AS total_sqls,
        SUM(deals_won) AS total_won,
        ROUND(AVG(cac_eur), 0) AS avg_cac,
        ROUND(AVG(ltv_eur), 0) AS avg_ltv,
        ROUND(AVG(ltv_cac_ratio), 1) AS avg_ltv_cac_ratio
    FROM {{ ref('stg_bf_gtm') }}
    WHERE date_id = (SELECT MAX(date_id) FROM {{ ref('stg_bf_gtm') }})
    GROUP BY venture_id
) g ON v.venture_id = g.venture_id

ORDER BY f.mrr_eur DESC NULLS LAST
