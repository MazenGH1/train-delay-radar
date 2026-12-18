select strptime(l.day,'%Y%m%d')::date as service_date, l.trip as trip_id,
       coalesce(nullif(regexp_extract(l.station,'[0-9]{8}$'),''), l.station) as station_key,
       lower(rtrim(coalesce(t.route_id,l.line), ':')) as route_key,
       regexp_extract(l.origin,'[0-9]{8}$') as origin_key,
       regexp_extract(l.destination,'[0-9]{8}$') as destination_key,
       to_timestamp(l.eta-l.delay) as scheduled_arrival,
       to_timestamp(l.eta) as estimated_arrival, l.delay as delay_seconds,
       to_timestamp(l.feed_ts) as feed_time, l.received, l.snapshot, l.sequence
from {{ source('feeds', 'raw_live') }} l left join {{ source('feeds', 'raw_trips') }} t on l.trip=t.trip_id
