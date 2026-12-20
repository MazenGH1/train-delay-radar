# Train Delay Radar • release evidence

[Project](../README.md) · [Public snapshot](https://mazengh1.github.io/train-delay-radar/) · [CI runs](https://github.com/MazenGH1/train-delay-radar/actions/workflows/ci.yml) · [Pages deployments](https://github.com/MazenGH1/train-delay-radar/actions/workflows/pages.yml)

## Clean start on Windows, December 20, 2026

A fresh Git clone of commit `40b47a0` used the README's second-copy settings and the evaluated model from `demo/model.json`. The clone had no existing archive, DuckDB file, virtual environment or broker volume. Docker Desktop and Git were already installed. Git cloned the local repository before publication to exercise the new setup instructions. Subsequent commits in this release changed documentation only.

- Docker Compose v5.8.1 started four services. The warehouse initially waited for inputs, then retried and published automatically. The ingestion endpoint reported 8,768 arrivals, 1,168 skipped entries, zero validation failures and a fresh feed. Consumer lag reached zero.
- Browser checks at 1,440 and 390 CSS pixels returned HTTP 200, displayed 1,074 station markers and five exploratory scores, and exercised map zoom. The narrow check used browser emulation.
- All 19 Python tests passed across ingestion (9), warehouse and snapshot (2), dashboard (4) and ML (4). Ruff passed across all four environments. The warehouse test includes a dbt build on a recorded fixture.
- Two dbt runs over frozen inputs each passed 13 models and 26 tests. Each comparison found identical results in all seven marts. Counts were 3,407 station rows, 435 line rows, one service date and 8,768 rows each in the live fact and readable view. Both historical outputs were empty as expected before backfill.

The counts above describe one clean start. They are not fixed acceptance thresholds. Historical training and reporting use a separate backfilled dataset.

## Model results

The December 6–15 training split included 1,467,290 observed arrivals. December 16 was excluded. The December 17–19 holdout contained 463,390 arrivals. The target is a delay strictly over five minutes.

| Model | Cutoff | Precision | Recall | F1 | ROC-AUC | Brier |
|---|---:|---:|---:|---:|---:|---:|
| Constant training rate | 10% | Undefined | 0% | 0 | 0.5000 | 0.07124 |
| Logistic regression | 10% | 17.93% | 51.74% | 0.2663 | 0.7416 | 0.06614 |
| Logistic regression | 50% | 69.77% | 0.25% | 0.0050 | 0.7416 | 0.06614 |

The baseline generated no alerts. The [machine-readable report](model-metrics.json) records zero for undefined precision. At the 10% cutoff, 103,204 alerts included many false positives. At 50%, only 129 stops triggered alerts. [Model design and reproduction](MODEL_CARD.md)

## Limits and three follow-up experiments

The single broker cannot tolerate disk loss. Collection downtime left gaps in live history. The historical archive has missing station names and incomplete coverage. Latest estimates can outlive a cancellation. A scheduled Pages sample cannot represent a whole day. The model omits incident information and has only three holdout days.

1. Record each forecast at a fixed lead time, match it to an observed arrival, and report unmatched coverage.
2. Benchmark incremental dbt rebuilds by date against full rebuilds, including corrected historical files.
3. Evaluate calibration across seasons and stations before choosing any operational alert threshold.

## CV • two lines

Built a Dockerized French rail pipeline with Python, Redpanda, Parquet, DuckDB and dbt, and published a scheduled GitHub Pages demo alongside a local Streamlit dashboard.<br>
Evaluated logistic regression on 463,390 held-out arrivals, achieving 0.742 ROC-AUC versus a 0.500 baseline for delays over five minutes.

## Tracked files at release

Regenerate the inventory with `git ls-files`. Local data, credentials, database files and generated HTML are excluded.
```text
.dockerignore
.env.example
.github/workflows/ci.yml
.github/workflows/pages.yml
.gitignore
DATA_LICENSE.md
DESIGN_DECISIONS.md
Dockerfile
Dockerfile.dashboard
Dockerfile.ml
Dockerfile.warehouse
INTERVIEW_PREP.md
Makefile
README.md
compose.yaml
dashboard/app.py
dashboard/map.js
dashboard/metrics.py
dashboard/regions.txt
dashboard/render.py
dashboard/requirements.txt
dashboard/risk.py
dashboard/style.css
dashboard/test_metrics.py
dashboard/test_risk.py
demo/__init__.py
demo/build.py
demo/model.json
demo/test_snapshot.py
docs/FINAL_REPORT.md
docs/GLOSSARY.md
docs/MODEL_CARD.md
docs/OPERATIONS.md
docs/model-metrics.json
docs/screenshots/desktop.png
docs/screenshots/model.png
docs/screenshots/phone.png
ml/__init__.py
ml/baseline.py
ml/evaluate.py
ml/features.py
ml/requirements.txt
ml/score.py
ml/test_baseline.py
ml/test_evaluate.py
ml/test_features.py
ml/test_train.py
ml/train.py
pytest.ini
radar/__init__.py
radar/__main__.py
radar/feed.py
radar/pipeline.py
radar/sources.py
radar/storage.py
requirements.txt
tests/check_archive.py
tests/fixtures/routes.csv
tests/fixtures/sncf.pb
tests/fixtures/stops.csv
tests/fixtures/trips.csv
tests/test_pipeline.py
warehouse/__init__.py
warehouse/__main__.py
warehouse/dbt_project.yml
warehouse/load.py
warehouse/models/intermediate/int_latest_calls.sql
warehouse/models/intermediate/int_observed.sql
warehouse/models/marts/arrivals.sql
warehouse/models/marts/dim_date.sql
warehouse/models/marts/dim_line.sql
warehouse/models/marts/dim_station.sql
warehouse/models/marts/fact_observed_arrivals.sql
warehouse/models/marts/fact_stop_events.sql
warehouse/models/marts/observed_arrivals.sql
warehouse/models/schema.yml
warehouse/models/staging/stg_history.sql
warehouse/models/staging/stg_live.sql
warehouse/models/staging/stg_routes.sql
warehouse/models/staging/stg_stations.sql
warehouse/profiles.yml
warehouse/requirements.txt
warehouse/test_build.py
warehouse/tests/complete_mart.sql
warehouse/tests/valid_calls.sql
warehouse/tests/valid_history.sql
warehouse/tests/valid_stations.sql
```
