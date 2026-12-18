select event_key, service_date, train, categorie, station_key, line_key, scheduled_arrival,
       delay_seconds, delay_seconds>300 as delayed_over_5min
from {{ ref('int_observed') }}
