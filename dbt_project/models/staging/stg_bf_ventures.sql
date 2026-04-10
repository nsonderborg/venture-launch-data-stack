SELECT
    venture_id,
    name,
    stage,
    sector,
    hq_city,
    headcount,
    founded_month,
    bifrost_equity_pct,
    business_model
FROM {{ source('venture_stack', 'bf_ventures') }}
