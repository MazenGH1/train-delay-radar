select * from {{ ref('fact_stop_events') }}
where delay_seconds is null or delay_seconds <> date_diff('second',scheduled_arrival, estimated_arrival)
   or delayed_over_5min is distinct from (delay_seconds > 300)
   or abs(delay_seconds)>86400 or feed_time is null
