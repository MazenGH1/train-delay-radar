select * from {{ ref('dim_station') }}
where latitude not between -90 and 90 or longitude not between -180 and 180
   or nullif(trim(station_name),'') is null or station_name like 'StopPoint:%'
