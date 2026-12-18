select regexp_extract(stop_id, '[0-9]{8}$') as station_key,
       trim(stop_name) as station_name,
       try_cast(stop_lat as double) as latitude, try_cast(stop_lon as double) as longitude
from {{ source('feeds', 'raw_stops') }}
where station_key <> '' and trim(stop_name) <> ''
qualify row_number() over(partition by station_key order by location_type desc, stop_id)=1
