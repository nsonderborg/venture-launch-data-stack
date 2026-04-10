SELECT
    channel_id,
    channel_name,
    channel_type,
    platform
FROM {{ source('venture_stack', 'bf_channels') }}
