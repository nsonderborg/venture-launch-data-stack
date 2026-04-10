SELECT
    id              AS company_id,
    venture_id,
    name,
    domain,
    industry,
    employee_count,
    country,
    created_at
FROM {{ source('venture_stack', 'companies') }}
