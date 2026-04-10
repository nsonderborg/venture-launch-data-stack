SELECT
    id          AS lead_id,
    contact_id,
    venture_id,
    status,
    source,
    created_at,
    updated_at
FROM {{ source('venture_stack', 'leads') }}
