select * from {{ ref('fact_observed_arrivals') }}
where delay_seconds is null or abs(delay_seconds)>86400
   or scheduled_arrival is null or delayed_over_5min is distinct from (delay_seconds>300)
