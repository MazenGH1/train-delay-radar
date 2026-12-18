-- Newer estimates replace previous estimates of the same scheduled call.
select * exclude(received, sequence, snapshot),
       case when route_name is null then 'span:' || origin_key || ':' || destination_key
            else route_key end as line_key
from {{ ref('stg_live') }} left join {{ ref('stg_routes') }} using(route_key)
qualify row_number() over (
    partition by service_date, trip_id, station_key, scheduled_arrival
    order by feed_time desc, received desc, snapshot desc, sequence desc, delay_seconds desc
)=1
