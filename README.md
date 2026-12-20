# Train Delay Radar

Train Delay Radar collects French train updates, archives the original feeds and builds a local DuckDB warehouse with dbt. The Streamlit dashboard reads that warehouse to display station delays, line rankings and pipeline freshness. A logistic regression estimates next-hour delay risk from station and timetable information.

## Live dashboard

Run `docker compose up --build -d` and open [Train Delay Radar](http://localhost:8501). The address is local to this PC. On a fresh installation the app waits for the first successful warehouse build.

![Train Delay Radar desktop screenshot](docs/screenshots/desktop.png)

[Phone layout](docs/screenshots/phone.png) · [Ingestion health](http://localhost:8000/health)

- **Cards and map** use stops in the latest feed snapshot with estimated arrivals in the preceding 60 minutes. The train count uses distinct service days and trip IDs. Delay and late share are per stop. Early arrivals reduce the average. Select a marker for its name, average and stop count. Zoom with + and drag to pan.
- **Today** includes available estimates for stops scheduled up to the snapshot time on the current Paris calendar day. The ranking groups by displayed line name, requires five stops and weights each stop equally. Multiple stops can belong to a single delayed train. The hourly chart groups by scheduled Paris hour. Missing hours can indicate gaps in collection.
- **Freshness** is checked every minute. The app caches aggregates by warehouse file version and day. The ingestion and chart clocks can differ because downloads run every two minutes and warehouse builds about every ten. At default settings, warnings appear after six minutes without fresh feed data or fifteen minutes without fresh chart data. This panel monitors data age and batch counts, not broker connectivity.
- **Interpretation** These are SNCF estimates, separate from recorded historical arrivals. Coverage depends on the feed. A line with a high delay for a few stops may not represent the whole service. The separate next-hour panel ranks upcoming stops by estimated risk of a delay over five minutes. Run `make train` after loading the historical dates. See the [model card](docs/MODEL_CARD.md) for reproduction, scores, leakage checks and coverage gaps.
- **Checks** Run `make test` and `make lint` after building the images. For the dashboard alone run `docker compose exec dashboard python -m pytest -q -p no:cacheprovider dashboard/test_metrics.py`.

Map outlines are a simplified mainland projection of [IGN Admin Express COG 2018 via Grégoire David](https://github.com/gregoiredavid/france-geojson), [Licence Ouverte](https://www.etalab.gouv.fr/licence-ouverte-open-licence/). The local vector layer requires no tile server or key. Stations outside the map bounds or missing coordinates can still contribute to the cards.

## Warehouse quick start

In PowerShell from the project folder, start Docker Desktop and run the following. On a new installation, allow the first timetable and live snapshot to arrive. Look for `Published data/radar.duckdb` in the logs.

```powershell
docker compose up --build -d
docker compose logs --tail 10 warehouse
docker compose exec warehouse python -m warehouse preview
```

The preview shows ten recent estimates with station names, route labels, Paris local times and signed delays in seconds. A value of 600 means ten minutes late. The warehouse refreshes ten minutes after each successful build. Feed collection runs independently every two minutes.

| Command | Purpose |
|---|---|
| `make dbt` | Rebuild and test immediately |
| `make preview` | Display sample rows and naming coverage |
| `make verify` | Run dbt twice on frozen data and compare every mart |
| `make test` | Run ingestion, warehouse, dashboard and model tests |
| `make lint` | Check application and trainer Python |

The equivalent verification command without Make is `docker compose run --rm --no-deps warehouse python -m warehouse verify`. It can run while the services are active. A file lock serializes publishers. Each build uses a private database and replaces the published file only after dbt succeeds. Reopen any long-lived read connection to see a new snapshot.

### From raw messages to SQL

1. Python unpacks the Parquet envelopes. It caches decoded live snapshots by checksum under data/decoded-v1. The newest timetable provides reference names. dbt runs in an isolated environment because its Protobuf dependency differs from the feed reader.
2. **Staging** standardizes dates, station codes and timestamps. It filters historical data to observed arrivals with usable delays and no cancellation.
3. **Intermediate** keeps the newest estimate per service date, trip, station and scheduled instant. A new delay changes the estimate for that call. Historical keys use service date, train, category, endpoints, stop order, station and scheduled time.
4. **Marts** connect two fact tables to three shared dimensions. A fact is a measurable event. A dimension describes the station, line or service date. Use the named views for analysis.

```mermaid
erDiagram
  DIM_STATION ||--o{ FACT_STOP_EVENTS : station
  DIM_LINE ||--o{ FACT_STOP_EVENTS : line
  DIM_DATE ||--o{ FACT_STOP_EVENTS : day
  DIM_STATION ||--o{ FACT_OBSERVED_ARRIVALS : station
  DIM_LINE ||--o{ FACT_OBSERVED_ARRIVALS : line
  DIM_DATE ||--o{ FACT_OBSERVED_ARRIVALS : day
```

The `arrivals` view gives the last available estimate for each call in `fact_stop_events`. A later cancellation or disappearance can leave an older estimate. Check feed_time when measuring current conditions. An arrow in a live label indicates a fallback based on the reported stops. The timetable can include connecting coaches. The `observed_arrivals` view uses `fact_observed_arrivals` and historical origin–destination pairs. Some archive locations lack names in both sources and appear as Unknown. Avoid adding both populations together. They can overlap and use different line definitions.

Try this SQL in a read-only DuckDB connection to data/radar.duckdb.

```sql
select station_name, line_name, count(*) as calls,
       round(avg(delay_seconds)/60, 1) as average_minutes
from arrivals
group by station_name, line_name
having count(*) >= 5
order by average_minutes desc
limit 10;
```

### How to check idempotency

Verification saves a copy of the first build and reruns dbt over the populated database. It compares all seven outputs in both directions with `EXCEPT ALL`, which catches repeated rows and changed values. Separate builds can differ as new trains arrive. dbt also checks unique keys, missing values, references, coordinates, label placeholders, delay arithmetic and completeness. The offline test uses five recorded trains, matching SNCF timetable excerpts in tests/fixtures and a simulated correction. It expects 94 estimates to produce 47 calls with the correction preserved.

The historical table starts empty until a daily file is collected or loaded manually. Full rebuilds scan accumulated history and will slow as it grows. The service retries failed builds after 30 seconds. Check warehouse logs separately from the ingestion health endpoint.

## Try it in PowerShell

From this project folder, use the existing virtual environment. For a fresh checkout with Python 3.12, first run `py -3.12 -m venv .venv` and `.\.venv\Scripts\python.exe -m pip install -r requirements.txt`.

```powershell
.\.venv\Scripts\python.exe -m radar replay
(Get-Content data/demo/rolling.json -Raw | ConvertFrom-Json).windows | Select-Object -First 5 | Format-Table
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\ruff.exe check radar tests
```

Replay reads five real train updates offline. Expect 47 arrivals, 5 skipped entries and 0 errors. Repeat the command and check that only one file appears under data/demo/raw. The test broker is librdkafka's local simulator.

For a single direct download, run the following while the Compose pipeline is stopped. These commands bypass the broker. The historical download is optional and can be tens of MB.

```powershell
.\.venv\Scripts\python.exe -m radar live
.\.venv\Scripts\python.exe -m radar static
.\.venv\Scripts\python.exe -m radar history --day 2026-12-16
Get-ChildItem data/raw -Recurse -File
(Get-Content data/rolling.json -Raw | ConvertFrom-Json).windows | Where-Object { $_.group -eq 'line' -and $_.minutes -eq 60 } | Sort-Object trains -Descending | Select-Object -First 10 | Format-Table
```

## Run continuously with Docker Desktop

On Windows 11, open PowerShell as Administrator and run `wsl --install` if WSL is missing. Restart and finish any Linux setup prompts. Run `wsl --update` and `wsl --version` (WSL 2.1.5 or later). Install [Docker Desktop for Windows x86_64](https://docs.docker.com/desktop/setup/install/windows-install/) with the WSL 2 backend. Start Docker Desktop, use Linux containers and wait for the engine. Open a fresh PowerShell in this project.

```powershell
docker version
docker compose version
docker compose config --quiet
docker compose up --build -d
docker compose ps
docker compose logs --tail 30 radar
Invoke-RestMethod http://localhost:8000/health
docker compose exec broker rpk topic describe sncf.raw
```

Look for both Client and Server in Docker version output. Wait for the first poll before checking health. Run `docker compose down` to stop. The data folder and named broker volume persist. See [Microsoft WSL setup](https://learn.microsoft.com/en-us/windows/wsl/install) for installation help.

## Follow one message

1. A scheduler asks SNCF for one full snapshot every two minutes. The producer puts its original binary bytes in a named queue called sncf.raw. Set POLL_SECONDS in .env to slow polling. The minimum is 120 seconds.
2. Redpanda holds the messages for a day. The consumer reads them in order. A broker lets collection continue during a short processing backlog. This local version runs both clients in one Python process, so a process outage pauses both.
3. The consumer stores the original bytes inside a Parquet file under data/raw/live by UTC receipt date. A SHA-256 checksum gives identical bytes the same filename within a day. It acknowledges the message only after processing. If interrupted, the broker can deliver it again.
4. The decoder reads Protobuf, the compact binary format SNCF uses. Invalid snapshots and bad records produce reports in data/invalid and, in broker mode, sncf.invalid. Reports reference the raw file by checksum and include up to 50 examples. A replay can repeat a report.
5. SQLite holds temporary state in data/rolling.db. A service day, trip, station and scheduled arrival identify a call. A newer estimate replaces the previous one. The consumer writes data/rolling.json for the last 30 and 60 minutes relative to feed time.
6. The health endpoint reports the latest batch. HTTP 503 indicates missing or stale feed time after three polling intervals (minimum six minutes). Counts are per snapshot. HTTP errors retry up to three times with backoff. Check logs for failed downloads.
7. Timetables are checked daily using ETags. The previous day's historical CSV is requested at 14:15 Paris time. These batch files go directly to Parquet. Use the history command to fill gaps.

## Reading the numbers

Each group counts a train once using its latest qualifying arrival. Mean delay is signed seconds, so early trains reduce the mean. A late share of 0.25 means one in four trains exceeded 300 seconds. Windows exclude future arrivals. Skips include cancellations and stops missing an explicit arrival time or delay. These are recent SNCF estimates, not confirmed punctuality statistics. A cancellation or disappearance can leave a prior estimate in the window until it expires. Line IDs use the feed route or a provisional identifier extracted from SNCF trip IDs. Static joins and station normalization come later.

## Verify recovery in PowerShell

Wait for a healthy batch and zero lag. CURRENT-OFFSET is the next message the
consumer expects. The following commands briefly interrupt only the local broker.

```powershell
Invoke-RestMethod http://localhost:8000/health
docker compose exec broker rpk group describe radar-storage-v1
docker compose stop broker
docker compose start broker
docker compose exec broker rpk group describe radar-storage-v1
# After the next two-minute poll
docker compose logs radar | Select-String processed_offset
docker compose exec broker rpk group describe radar-storage-v1
Invoke-RestMethod http://localhost:8000/health
```

The first processed offset after restart should equal the previous committed
position. Check for gaps and repeats and confirm lag returns to zero. To compare
the broker payloads with the raw files, use a start offset and an exclusive end.
For example, to check offsets 0 and 1 while both are still retained, run
`Get-Content tests/check_archive.py -Raw | docker compose exec -T radar python - 0 2`.
This reader does not commit offsets. A short restart between polls tests
recovery of accepted messages. A long outage can still lose new snapshots
if publishing times out. Storage and offset commits are separate operations,
so replay after a crash is possible.

### Local test on December 18, 2026

With Redpanda v25.2.9, the first stop/start preserved committed position 1.
The next message at offset 1 contained the same cached bytes as offset 0.
Both mapped to one Parquet file. The scheduler now waits for any remaining
cache interval once at startup and fetches on each scheduled tick.

After rebuilding the app, we stopped the broker with position 2 committed
and offset 2 waiting in the topic. The group temporarily showed one pending
message during reassignment. It recovered without manual intervention,
processed offset 2 and committed 3 with zero lag. The stored bytes matched
the broker payload and the health endpoint returned HTTP 200. This tests
a single-node stop/start with its persistent volume intact.

## What counts as skipped?

The health endpoint includes skip_reasons. In the December 18 sample with
checksum prefix a26dc385, 1,667 first updates had departures only, 87 stops
were explicitly skipped and 32 trips were cancelled. These 1,786 expected
exclusions account for 99.67% of the 1,792 skips. Six later stops (0.33%)
had departures without arrival data. Review these as incomplete for arrival
analytics. They are not necessarily invalid messages. A first update is
not guaranteed to be the scheduled origin. A cancellation counts once per
trip, other exclusions once per stop. These percentages describe one snapshot.

## Data attribution

[Horaires SNCF, SNCF Voyageurs](https://transport.data.gouv.fr/datasets/horaires-sncf) under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) and the portal's specific conditions. tests/fixtures/sncf.pb contains the first five entities of the December 18, 2026 Trip Updates feed, reserialized with its header. The sample and derived database are offered under ODbL 1.0.

Retards des trains : [Train Nomade](https://trainnomade.fr/donnees/retards-trains/), d’après les données SNCF Voyageurs (ODbL 1.0). Historical files are downloaded locally and excluded from Git.
