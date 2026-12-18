with days as (
    select service_date from {{ ref('int_latest_calls') }}
    union select service_date from {{ ref('int_observed') }}
)
select service_date, isodow(service_date) as weekday, month(service_date) as month_number,
       year(service_date) as year_number, isodow(service_date)>=6 as is_weekend from days
