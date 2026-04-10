SELECT
    date_id,
    month_name,
    month_num,
    quarter,
    year,
    is_current_month
FROM {{ source('venture_stack', 'bf_dates') }}
