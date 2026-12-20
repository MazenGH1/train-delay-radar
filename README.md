# Train Delay Radar

[![Live demo](https://img.shields.io/badge/Live_demo-Periodic_snapshot-00796b?style=for-the-badge)](https://mazengh1.github.io/train-delay-radar/) [![CI](https://github.com/MazenGH1/train-delay-radar/actions/workflows/ci.yml/badge.svg)](https://github.com/MazenGH1/train-delay-radar/actions/workflows/ci.yml)

Train Delay Radar turns repeated SNCF updates into a map of station delays, a ranking of affected lines and an exploratory estimate of the chance that an upcoming train arrives over five minutes late. The local pipeline archives the original messages, keeps one current estimate per scheduled stop and checks the warehouse before publishing it. A separate historical dataset supplies observed arrivals for model evaluation.

**[Explore the public snapshot](https://mazengh1.github.io/train-delay-radar/)** · [Design decisions](DESIGN_DECISIONS.md) · [Model card](docs/MODEL_CARD.md) · [Interview guide](INTERVIEW_PREP.md) · [Glossary](docs/GLOSSARY.md) · [Release evidence and file list](docs/FINAL_REPORT.md)

![Desktop dashboard with a station map, delayed lines, hourly averages and pipeline health](docs/screenshots/desktop.png)

[Full phone screenshot](docs/screenshots/phone.png) · [Prediction panel screenshot](docs/screenshots/model.png)

## What the numbers mean

| | Local Streamlit | GitHub Pages |
|---|---|---|
| Collection | One feed request every two minutes by default | One feed sample per successful build |
| Updates | DuckDB rebuilds about every ten minutes. Health refreshes every minute. | Scheduled at 00:17, 06:17, 12:17 and 18:17 UTC. Runs can be delayed. |
| Next hour | Upcoming scheduled stops when the feed and charts are fresh | The hour after the displayed generation time |
| History | Accumulates while the pipeline runs | Only the published sample, even for charts labelled today |

The cards and map use the latest warehouse feed and the preceding hour of estimated arrivals. The train count uses distinct services. Average delay and late share count **stops**, so one train can contribute several times. Early arrivals reduce the average. Today's ranking groups by displayed line name, requires five stops and excludes future scheduled calls. Times use Europe/Paris. Select a map marker for details.

## Architecture

```mermaid
flowchart TD
    RT[SNCF GTFS-Realtime] --> P[Python poller]
    P --> B[Redpanda]
    B --> C[Consumer]
    C --> Q[Invalid record reports]
    C --> R[SQLite rolling state and health JSON]
    C --> A[Raw Parquet by date]
    S[SNCF timetable and Train Nomade archives] --> A
    A --> D[DuckDB and dbt staging]
    D --> I[Intermediate models]
    I --> M[Checked facts and dimensions]
    M --> UI[Local Streamlit dashboard]
    R -->|Health JSON| UI
    M -->|Observed arrivals| T[Offline logistic regression]
    T -->|Versioned coefficients| UI
    RT --> J[Scheduled GitHub Actions build]
    G[SNCF timetable and evaluated model] --> J
    J -->|Temporary dbt build| H[GitHub Pages HTML and data download]
```

Follow [one message through the system](docs/OPERATIONS.md) for the star schema, a sample SQL query, replay commands and broker restart evidence.

## Run locally

Install Git and Docker with the Compose plugin. On Windows, start [Docker Desktop](https://docs.docker.com/desktop/setup/install/windows-install/) with Linux containers and the WSL 2 backend. If WSL is missing, follow [Microsoft's installation steps](https://learn.microsoft.com/en-us/windows/wsl/install) and restart. Open PowerShell and check that `docker version` shows both Client and Server. The app needs internet access to download images and feeds. No API key, host Python or Make installation is required to start it.

```sh
git clone https://github.com/MazenGH1/train-delay-radar.git
cd train-delay-radar
docker compose version
```

**First run only.** Copy the evaluated coefficients to enable the next-hour panel without retraining. Skip this step if you already trained a local model. On Windows use PowerShell in the cloned folder.

```powershell
New-Item -ItemType Directory -Force data/models
Copy-Item demo/model.json data/models/current.json
```

On macOS or Linux use `mkdir -p data/models && cp demo/model.json data/models/current.json`. The containers run as an unprivileged user. On native Linux make sure UID 1000 can write to `data/`.

**Optional second copy.** If the normal ports are busy, use a separate clone and create a `.env` file there with the following lines. Use ports 18501 and 18000 for the links below in that case.

```dotenv
COMPOSE_PROJECT_NAME=radar-clean
HEALTH_PORT=18000
DASHBOARD_PORT=18501
```

**Start** from the project directory on any platform.

```sh
docker compose up --build -d
docker compose ps
docker compose logs --tail 12 warehouse
```

Open the [dashboard](http://localhost:8501) and [ingestion health](http://localhost:8000/health). The first warehouse build may wait for a live feed and timetable. Wait for `Published data/radar.duckdb`, then run `docker compose exec warehouse python -m warehouse preview`. If the page is still waiting, check `docker compose logs --tail 30 radar warehouse`. HTTP 503 indicates missing or stale feed time. The historical table starts empty and fills through daily imports or a backfill.

Run `docker compose down` to stop the services. Raw files and the database remain in `data/`. The broker uses a named Docker volume. The optional [environment example](.env.example) shows default ports and the minimum polling interval.

## Test and reproduce

After starting the stack, run the following from the root. The first four commands use fixtures, including a real SNCF sample with a simulated correction. The last command requires the first successful warehouse build.

```sh
docker compose run --rm --no-deps radar python -m pytest -q -p no:cacheprovider
docker compose run --rm --no-deps warehouse python -m pytest -q -p no:cacheprovider warehouse/test_build.py demo
docker compose run --rm --no-deps dashboard python -m pytest -q -p no:cacheprovider dashboard
docker compose run --rm --build --no-deps trainer python -m pytest -q -p no:cacheprovider ml
docker compose run --rm --no-deps warehouse python -m warehouse verify
```

Verification freezes the input, builds twice and compares all seven outputs in both directions, including duplicate rows. Normal live rebuilds may differ because new data arrives.

With GNU Make installed, `make history` scans Git history for secrets and blobs of 1 MiB or more. `make audit` checks the four pinned dependency lists. Run `docker compose --profile training build`, `make lint` and `make test` to reproduce the remaining [CI checks](.github/workflows/ci.yml). The warehouse fixture runs `dbt build`, including the SQL tests. `make verify` runs the two-build check.

- **Static site** — Run `make snapshot` and open `data/site/index.html`. The [Pages workflow](.github/workflows/pages.yml) publishes only the HTML and downloadable data. A failed build leaves the last successful snapshot available.
- **Model** — Follow the [backfill instructions](docs/MODEL_CARD.md#reproduction) before `make train`. The training dates are fixed. The trainer saves a versioned JSON file locally. The static demo uses the checked-in coefficient export separately.

## Model results

The model uses station, scheduled hour and weekday. It trained on 1,467,290 observed stops from December 6–15, 2026. December 16 was reserved as a buffer. Testing covered 463,390 stops on December 17–19. The table uses the preselected 10% alert cutoff.

| Predictor | Precision | Recall | F1 | ROC-AUC | Brier ↓ |
|---|---:|---:|---:|---:|---:|
| Training late rate (7.26%) | Undefined | 0% | 0 | 0.5000 | 0.07124 |
| Logistic regression | 17.93% | 51.74% | 0.2663 | 0.7416 | 0.06614 |

The baseline raised no alerts. The model improved risk ranking, but roughly 82% of its alerts were false positives. These are **exploratory estimates**. The test measures scheduled arrivals across the archive. It does not validate the exact set of trains visible an hour in advance. [Recorded metrics](docs/model-metrics.json)

## Stack

| Tool | Why it is here |
|---|---|
| Python, Requests, Protobuf and Pydantic | Fetch, decode and validate the binary feed. |
| APScheduler | Schedule polling and batch downloads within one Python process. |
| Redpanda and confluent-kafka | Buffer snapshots and resume consumption from committed offsets. |
| PyArrow and Parquet | Store original payloads in compressed, replayable date partitions. |
| SQLite | Keep bounded rolling state for 30- and 60-minute statistics. |
| DuckDB and dbt Core | Run analytical SQL locally and test each transformation before publishing. |
| scikit-learn | Fit a regularized, interpretable classifier and compare it with a constant probability. |
| Streamlit, SVG and JavaScript | Serve a responsive map with local boundaries and no map API key. |
| Docker Compose | Start isolated services and keep conflicting dependencies separate. |
| pytest, Ruff, Gitleaks and pip-audit | Check behavior, code quality, history and known dependency vulnerabilities. |
| GitHub Actions and Pages | Run CI and publish a static sample independently of the local PC. |

## Sources and licences

- [SNCF Voyageurs](https://transport.data.gouv.fr/datasets/horaires-sncf) supplies GTFS schedules and GTFS-Realtime Trip Updates under [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) and the portal's specific conditions.
- Retards des trains : [Train Nomade](https://trainnomade.fr/donnees/retards-trains/), d'après le temps réel SNCF Voyageurs. ODbL 1.0. Only recorded passages with usable arrivals enter the training labels.
- [IGN Admin Express COG 2018 via France GeoJSON](https://github.com/gregoiredavid/france-geojson) supplies the simplified mainland boundaries under Licence Ouverte.

See [data attribution and reuse terms](DATA_LICENSE.md). The Pages footer links the machine-readable snapshot.

## Limitations and next steps

The local collection gap during December 18–20 remains. Daily archives restore observations but cannot recreate historical live forecasts. An update that disappears or is cancelled can leave an earlier estimate in the warehouse. Some historical names are missing. One broker and full warehouse rebuilds suit a local demonstration. Long outages, disk loss and growing history need more work.

1. Save timestamped forecasts and match them to later observations to test a true 60-minute lead time.
2. Rebuild only affected service dates and compare the results with full rebuilds.
3. Extend the test period across seasons and measure calibration and false alarms by station.
