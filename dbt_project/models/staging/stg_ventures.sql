SELECT
    id          AS venture_id,
    name,
    industry_focus,
    founded_date,
    created_at
FROM {{ source('venture_stack', 'ventures') }}
