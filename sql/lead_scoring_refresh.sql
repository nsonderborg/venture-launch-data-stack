-- Lead Scoring Refresh
-- ====================
-- Business question: Recompute all lead scores based on current data.
--
-- Calculates a 0-100 score for every lead using four weighted factors:
--   - industry_match (25 pts): does the company's industry align with the venture focus?
--   - company_size   (25 pts): mid-market companies score highest for SaaS
--   - seniority      (25 pts): C-level and VP contacts are more valuable
--   - activity_count  (25 pts): recent engagement signals buying intent
--
-- Uses INSERT ... ON CONFLICT to upsert — safe to run repeatedly.
--
-- Run with: psql -h localhost -U postgres -d venture_stack -f sql/lead_scoring_refresh.sql

INSERT INTO lead_scores (lead_id, venture_id, score, factors, scored_at)
SELECT
    l.id                                                AS lead_id,
    l.venture_id,

    -- Total score: sum of four factors, capped at 100
    LEAST(
        -- Industry match: 25 if company industry contains venture focus keyword
        CASE
            WHEN LOWER(co.industry) LIKE '%' || LOWER(SPLIT_PART(v.industry_focus, ' ', 1)) || '%'
            THEN 25 ELSE 0
        END
        +
        -- Company size bucket
        CASE
            WHEN co.employee_count BETWEEN 51 AND 200  THEN 25
            WHEN co.employee_count BETWEEN 201 AND 1000 THEN 20
            WHEN co.employee_count BETWEEN 10 AND 50   THEN 15
            WHEN co.employee_count > 1000               THEN 10
            ELSE 5
        END
        +
        -- Seniority of the contact
        CASE c.seniority
            WHEN 'C-level'  THEN 25
            WHEN 'VP'       THEN 20
            WHEN 'Director' THEN 15
            WHEN 'Manager'  THEN 10
            ELSE 5
        END
        +
        -- Activity engagement: min(count * 5, 25)
        LEAST(COALESCE(act.activity_count, 0) * 5, 25),
        100
    )                                                   AS score,

    -- Store factor breakdown as JSONB for transparency
    JSONB_BUILD_OBJECT(
        'industry_match',
        CASE
            WHEN LOWER(co.industry) LIKE '%' || LOWER(SPLIT_PART(v.industry_focus, ' ', 1)) || '%'
            THEN 25 ELSE 0
        END,
        'company_size',
        CASE
            WHEN co.employee_count BETWEEN 51 AND 200  THEN 25
            WHEN co.employee_count BETWEEN 201 AND 1000 THEN 20
            WHEN co.employee_count BETWEEN 10 AND 50   THEN 15
            WHEN co.employee_count > 1000               THEN 10
            ELSE 5
        END,
        'seniority',
        CASE c.seniority
            WHEN 'C-level'  THEN 25
            WHEN 'VP'       THEN 20
            WHEN 'Director' THEN 15
            WHEN 'Manager'  THEN 10
            ELSE 5
        END,
        'activity_count',
        LEAST(COALESCE(act.activity_count, 0) * 5, 25)
    )                                                   AS factors,

    NOW()                                               AS scored_at

FROM
    leads l
    JOIN contacts c     ON l.contact_id = c.id
    JOIN ventures v     ON l.venture_id = v.id
    LEFT JOIN companies co ON c.company_id = co.id
    LEFT JOIN LATERAL (
        SELECT COUNT(*) AS activity_count
        FROM activities a
        WHERE a.lead_id = l.id
    ) act ON TRUE

ON CONFLICT (lead_id) DO UPDATE SET
    score     = EXCLUDED.score,
    factors   = EXCLUDED.factors,
    scored_at = EXCLUDED.scored_at;
