select s.station_name, l.line_name, f.service_date, f.train, f.categorie,
       f.scheduled_arrival at time zone 'Europe/Paris' as scheduled_paris,
       f.delay_seconds, f.delayed_over_5min
from {{ ref('fact_observed_arrivals') }} f
join {{ ref('dim_station') }} s using(station_key)
join {{ ref('dim_line') }} l using(line_key)
