with names as (
    select station_key, station_name, latitude, longitude, 1 as priority from {{ ref('stg_stations') }}
    union all
    select station_key, nullif(trim(gare),''), null, null, 2 from {{ ref('int_observed') }}
    union all
    select origine_uic, nullif(trim(origine),''), null, null, 3 from {{ ref('stg_history') }} where origine_uic is not null
    union all
    select destination_uic, nullif(trim(destination),''), null, null, 3 from {{ ref('stg_history') }} where destination_uic is not null
    union all
    select station_key, null, null, null, 4 from {{ ref('int_latest_calls') }}
)
select station_key, coalesce(station_name,'Unknown station') as station_name, latitude, longitude
from names
qualify row_number() over(partition by station_key order by station_name is null, priority, station_name)=1
