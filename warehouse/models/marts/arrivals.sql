{{ config(materialized='view') }}
select s.station_name, l.line_name, l.label_source, f.service_date,
       f.scheduled_arrival at time zone 'Europe/Paris' as scheduled_paris,
       f.estimated_arrival at time zone 'Europe/Paris' as estimated_paris,
       f.delay_seconds, f.delayed_over_5min, f.feed_time
from {{ ref('fact_stop_events') }} f
join {{ ref('dim_station') }} s using(station_key)
join {{ ref('dim_line') }} l using(line_key)
