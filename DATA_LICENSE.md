# Data sources and reuse

Train Delay Radar uses data from [SNCF Voyageurs, Horaires SNCF](https://transport.data.gouv.fr/datasets/horaires-sncf) (GTFS schedules and GTFS-Realtime Trip Updates) under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/) and the [French National Access Point's specific conditions](https://doc.transport.data.gouv.fr/le-point-d-acces-national/cadre-juridique/conditions-dutilisation-des-donnees/licence-odbl). The recorded fixtures are excerpts of December 18, 2026.

Retards des trains : [Train Nomade](https://trainnomade.fr/donnees/retards-trains/), d'après le temps réel SNCF Voyageurs. Historical observations from December 6–19, 2026 were used to develop the exploratory model. See the [model card](docs/MODEL_CARD.md) for exclusions, dates and evaluation.

The railway fixtures, derived databases and published snapshot data are offered under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/). Keep attribution and licence notices with redistributions and share publicly used adaptations under the same terms. The Pages footer links the corresponding machine-readable snapshot. The transformation methods are available in radar, warehouse, dashboard and demo. The evaluated coefficient export in demo/model.json is also offered under ODbL 1.0. No endorsement by the publishers is implied.

Map outlines © IGN, Admin Express COG 2018, via [Grégoire David / France GeoJSON](https://github.com/gregoiredavid/france-geojson), [Licence Ouverte](https://www.etalab.gouv.fr/licence-ouverte-open-licence/). The mainland region outlines have been simplified and projected for the dashboard. These notices concern the data, not a licence for the application source code.
