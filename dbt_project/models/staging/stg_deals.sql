SELECT
    id                  AS deal_id,
    lead_id,
    venture_id,
    stage,
    value               AS deal_value,
    probability,
    expected_close_date,
    closed_at,
    created_at,
    updated_at
FROM {{ source('venture_stack', 'deals') }}
