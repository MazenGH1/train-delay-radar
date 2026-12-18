select lower(rtrim(route_id, ':')) as route_key,
       coalesce(nullif(nullif(trim(route_long_name), '-'), ''), nullif(nullif(trim(route_short_name), 'INCONNU'), '')) as route_name
from {{ source('feeds', 'raw_routes') }}
qualify row_number() over(partition by route_key order by route_name)=1
