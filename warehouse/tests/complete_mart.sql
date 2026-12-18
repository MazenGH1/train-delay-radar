select 1 where (select count(*) from {{ ref('arrivals') }}) = 0
or (select count(*) from {{ ref('arrivals') }}) <>
   (select count(*) from (select distinct service_date,trip_id,station_key,scheduled_arrival
                          from {{ ref('stg_live') }}))
or exists (select 1 from {{ ref('dim_line') }} where line_name like 'FR:Line:%' or trim(line_name) in ('','-','INCONNU'))
