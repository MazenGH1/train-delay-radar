# Glossary

[Project overview](../README.md) · [Interview guide](../INTERVIEW_PREP.md)

## Collection and recovery

| Term | Plain meaning in this project |
|---|---|
| GTFS | Timetable files listing stops, trips and routes. |
| GTFS-Realtime | Updates to a schedule, including estimated arrivals and cancellations. |
| Protobuf | The compact binary format of the realtime updates. |
| Polling | Requesting the feed repeatedly on a timer. |
| Backoff | Waiting longer between retries after a failure. |
| Broker | A service that holds messages until clients read them. Redpanda is the broker here. |
| Producer / consumer | The client that writes a message and the client that reads it. |
| Topic / partition | A named stream and one ordered part of it. |
| Committed offset | The next position a consumer group expects to read after a restart. |
| Lag | How far the consumer is behind the end of the stream. Zero lag alone cannot prove the source is fresh. |
| Retention | How long the broker is configured to keep old messages. |
| Dead-letter path | A place to record a processing problem and a reference to its original input. |
| Checksum | A fingerprint of bytes used to recognize repeated payloads. |
| Replay / backfill | Processing saved messages again / fetching missing historical files. |

## Storage and analysis

| Term | Plain meaning in this project |
|---|---|
| Parquet | A compressed file format. Each raw file holds one feed payload and its metadata. |
| Warehouse | A database organized for analysis. Here it is a local DuckDB file. |
| dbt model | A SQL query that defines a table or view. An ML model instead learns from examples. |
| Staging / intermediate / marts | Standardize fields, resolve business rules, then publish tables for analysis. |
| Grain | What one row represents, such as a train calling at a station. |
| Star schema | Facts linked to descriptive dimensions such as station, line and date. |
| Window function | SQL that compares related rows while keeping them separate. ROW_NUMBER ranks repeated updates. |
| Idempotency | Running the same job on the same inputs again leaves the same analytical result. |
| EXCEPT ALL | SQL that finds rows missing from another result, including unmatched duplicate copies. |
| Rolling window | A moving time interval, such as the 60 minutes ending at feed time. |
| Snapshot | A picture of the available data at one moment. |

## Model and publication

| Term | Plain meaning in this project |
|---|---|
| Feature / label | An input known before prediction / the outcome to predict. Here the label is a delay over 300 seconds. |
| Leakage | Accidentally using information that would be unavailable at prediction time. |
| Holdout | Later observations set aside for evaluation. |
| Baseline | A simple comparison predictor that assigns the same training late rate to every stop. |
| One-hot encoding | Giving each category its own indicator, such as whether the scheduled hour is 17. |
| Logistic regression | A weighted sum of indicators converted into a probability. Regularization discourages excessively large weights. |
| Log-odds | The natural log of probability divided by its complement, written log(p / (1 − p)). The feature chart uses this scale. |
| Precision / recall | Of alerts, the share actually late / of late arrivals, the share flagged. |
| F1 | The harmonic mean of precision and recall at a chosen threshold. |
| ROC-AUC | How often a random late stop scores above a random on-time stop, counting ties as half. |
| Brier score | Average squared difference between a probability and the zero-or-one outcome. Lower is better. |
| Calibration | Whether events assigned about 10% risk happen about one time in ten. |
| CI | Automated checks on pushes and pull requests. |
| GitHub Pages | Static hosting for the periodic demo. GitHub Actions performs the computations. |
| ODbL | The Open Database License. See the [reuse notices](../DATA_LICENSE.md) for attribution and sharing terms. |
