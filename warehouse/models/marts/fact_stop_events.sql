select sha256(to_json([service_date::varchar, trip_id, station_key, epoch(scheduled_arrival)::varchar])) as event_key,
       service_date, trip_id, station_key, line_key, scheduled_arrival, estimated_arrival,
       feed_time, delay_seconds, delay_seconds>300 as delayed_over_5min
from {{ ref('int_latest_calls') }}
