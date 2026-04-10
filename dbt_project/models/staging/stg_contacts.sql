SELECT
    id          AS contact_id,
    company_id,
    venture_id,
    first_name,
    last_name,
    first_name || ' ' || last_name AS full_name,
    email,
    role,
    seniority,
    source,
    created_at
FROM {{ source('venture_stack', 'contacts') }}
