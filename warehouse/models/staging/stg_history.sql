select try_cast("date" as date) as service_date, train, categorie, ordre,
       origine_uic, destination_uic, origine, destination, gare_uic as station_key, gare,
       try_cast(arrivee_prevue as timestamptz) as scheduled_arrival,
       try_cast(retard_arrivee_s as integer) as delay_seconds
from {{ source('feeds', 'raw_history') }}
where passage_constate='oui' and train_supprime='non' and arret_supprime='non'
  and service_date is not null and scheduled_arrival is not null
  and delay_seconds between -86400 and 86400
  and train is not null and gare_uic is not null and ordre is not null
