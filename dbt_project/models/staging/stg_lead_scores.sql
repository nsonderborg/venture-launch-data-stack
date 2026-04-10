SELECT
    id          AS lead_score_id,
    lead_id,
    venture_id,
    score,
    factors,
    ai_score,
    ai_reason,
    scored_at
FROM {{ source('venture_stack', 'lead_scores') }}
