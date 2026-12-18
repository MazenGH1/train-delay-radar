with labels as (
    select c.line_key, c.route_name, a.station_name as origin, b.station_name as destination
    from {{ ref('int_latest_calls') }} c

    left join {{ ref('dim_station') }} a on a.station_key=c.origin_key
    left join {{ ref('dim_station') }} b on b.station_key=c.destination_key
    union all
    select h.line_key, null, coalesce(h.origine,nullif(a.station_name,'Unknown station')),
           coalesce(h.destination,nullif(b.station_name,'Unknown station'))
    from {{ ref('int_observed') }} h
    left join {{ ref('dim_station') }} a on a.station_key=h.origine_uic
    left join {{ ref('dim_station') }} b on b.station_key=h.destination_uic
)
select line_key, coalesce(route_name, origin || ' → ' || destination, 'Unknown line') as line_name,
       case when route_name is not null then 'timetable'
            when line_key like 'od:%' then 'historical endpoints' else 'reported span' end as label_source
from labels
qualify row_number() over(partition by line_key order by route_name, origin, destination)=1
