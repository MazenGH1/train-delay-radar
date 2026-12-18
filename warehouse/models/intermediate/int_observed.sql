select *, 'od:' || coalesce(origine_uic,'?') || ':' || coalesce(destination_uic,'?') as line_key,
       sha256(to_json([service_date::varchar, train, categorie, origine_uic, destination_uic,
                       ordre, station_key, epoch(scheduled_arrival)::varchar])) as event_key
from {{ ref('stg_history') }}
qualify row_number() over(partition by event_key order by delay_seconds desc, gare, origine, destination)=1
