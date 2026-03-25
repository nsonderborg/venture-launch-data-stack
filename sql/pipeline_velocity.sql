-- Pipeline Velocity Report
-- ========================
-- Business question: How fast does each venture convert leads into closed deals?
--
-- Shows the average number of days from lead creation to deal close,
-- broken down by venture. Only considers deals that actually closed (won).
-- A shorter cycle signals a healthy, efficient sales motion.
--
-- Run with: psql -h localhost -U postgres -d venture_stack -f sql/pipeline_velocity.sql

SELECT
    v.name                                          AS venture,
    COUNT(d.id)                                     AS closed_deals,
    ROUND(AVG(
        EXTRACT(EPOCH FROM (d.closed_at - l.created_at)) / 86400
    ), 1)                                           AS avg_days_to_close,
    ROUND(MIN(
        EXTRACT(EPOCH FROM (d.closed_at - l.created_at)) / 86400
    ), 1)                                           AS fastest_close_days,
    ROUND(MAX(
        EXTRACT(EPOCH FROM (d.closed_at - l.created_at)) / 86400
    ), 1)                                           AS slowest_close_days,
    ROUND(AVG(d.value), 2)                          AS avg_deal_value
FROM
    deals d
    JOIN leads l    ON d.lead_id = l.id
    JOIN ventures v ON d.venture_id = v.id
WHERE
    d.stage = 'closed_won'
    AND d.closed_at IS NOT NULL
GROUP BY
    v.id, v.name
ORDER BY
    avg_days_to_close;
