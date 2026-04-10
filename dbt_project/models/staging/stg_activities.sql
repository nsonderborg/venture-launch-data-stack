SELECT
    id          AS activity_id,
    contact_id,
    lead_id,
    venture_id,
    type        AS activity_type,
    notes,
    created_at
FROM {{ source('venture_stack', 'activities') }}
