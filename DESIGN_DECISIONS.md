# Design decisions

[Run the project](README.md) · [Operations](docs/OPERATIONS.md) · [Model evidence](docs/MODEL_CARD.md)

The project answers two questions. What delays is SNCF reporting now? How often have similar scheduled stops arrived late? The first answer changes as estimates arrive. The second requires recorded outcomes. Keeping them separate drives the design.

## 1. Collect bulk updates and preserve the original bytes

SNCF GTFS gives route labels, coordinates and schedules. GTFS-Realtime supplies a network update in one request. A journey API such as Navitia would be useful for a passenger itinerary, but querying many journeys would require managing credentials and request limits. Bulk files also let a student replay the same input offline.

Python Requests provides timeouts and retry handling. The generated Protobuf bindings preserve the difference between a missing delay and zero. Pydantic checks the fields that enter analytics. A negative delay can mean an early train. The consumer keeps the input payload and reports invalid records separately. It validates after the broker accepts the snapshot, so a parsing failure need not destroy the evidence.

**Cost.** The binary payload inside each Parquet file is opaque to SQL. PyArrow handles compression and storage, while Python must decode it. The warehouse caches decoded snapshots. A flat CSV would be easier to inspect but would lose the exact original payload and its optional fields.

## 2. Use a single Redpanda node and explicit acknowledgements

A scheduled script writing files directly is simpler. Redpanda adds a durable buffer, ordered offsets within the partition and a way to test recovery. The confluent-kafka client also works with Kafka. This project uses one partition and one replica per topic to keep the Docker setup small.

The consumer saves the archive, updates rolling state and sends any invalid-record report before committing the next offset. A crash between writing and committing can cause a replay. Repeated payloads share a checksum filename within a UTC date. Repeated scheduled calls update the same state key. The broker and database never share one transaction, so the design does not guarantee exactly-once delivery.

**Evidence.** During a stop/start test, offset 2 was waiting with 2 committed. After recovery the consumer processed 2, committed 3 and returned to zero lag. A later extended shutdown exceeded retention and an offset expired. Both outcomes matter. See the [recovery procedure](docs/OPERATIONS.md#verify-recovery-in-powershell).

## 3. Keep scheduling and rolling state local

APScheduler runs the two-minute poll and daily reference downloads. Airflow would add a job history, dependency tracking and managed retries across jobs, along with extra services. The warehouse instead rebuilds in a separate loop and retries on failure. Missed archive days require backfilling.

SQLite stores short-lived rolling state. A streaming engine such as Flink would make partitioned state and late-event policies easier at larger scale. Here, a SQL window selects the most recent qualifying stop per train and group for 30 and 60 minutes. The dashboard calculates separate per-stop averages from DuckDB. These two averages can legitimately disagree.

**Cost.** Both broker clients live in the same Python process. A process outage pauses collection and consumption. The health endpoint measures feed age and batch counts. Inspect consumer lag and warehouse logs separately.

## 4. Publish one checked DuckDB file

DuckDB handles local joins and aggregations without a database server. PostgreSQL would be a stronger fit for multiple independent writers or remote clients. dbt adds dependency tracking and data tests to the SQL. It runs in its own Python environment because the feed decoder and dbt require different Protobuf versions.

- Staging converts dates and keys and filters historical labels.
- Intermediate SQL chooses one estimate by service date, trip, station and scheduled time. It uses feed time and deterministic tie-breakers. A timetable change that alters the scheduled instant can create a new key.
- The two facts share station, line and date dimensions. A live route ID and an archive endpoint pair can describe different groupings. Joining on a display label alone is unreliable.
- A file lock serializes publishers. Each run builds in a temporary directory, tests the result, copies it to a pending file and renames it into place. A failed build leaves the last published file available. Readers must reopen the file to see new data.

**Cost.** Full rebuilds are easy to verify but process more history every day. Incremental partitions would need rules for revised schedules and late files. The current two-build comparison is a useful reference for validating that change.

## 5. Prefer a simple probability model with a fixed comparison

The model uses one-hot station, scheduled hour and weekday indicators. A regularized logistic regression produces portable coefficients. A boosted tree could learn interactions but would be harder to explain and serve with a small scorer. We store JSON and check exported probabilities against scikit-learn.

The training rate gives a constant benchmark. Calendar splits mimic predicting later dates, with an excluded day for overnight trips. Daily archive files lack the sequence of information available to a forecaster. Using a final delay as a recent operational feature would leak the answer. Weather and current disruptions are outside this version.

**Cost.** Two services at the same station, hour and weekday get the same estimate. The feature chart measures average absolute variation in log-odds contributions. It cannot explain the cause of an individual delay. [Evaluation and thresholds](docs/MODEL_CARD.md#results)

## 6. Share a renderer across local and public views

Streamlit gives Python access to a read-only warehouse and caches results by file version. A small SVG map uses local geographic boundaries. Grafana offers strong time-series monitoring but would require another integration for the custom risk panel. Maintaining custom CSS and map interactions means checking layouts when Streamlit changes.

The public workflow fetches one sample, runs a temporary dbt build and publishes HTML plus a downloadable JSON file. It uses the checked-in model export. The local trainer does not update that export automatically. A hosted backend could retain continuous history but would require a running service and storage. Pages can keep the last successful snapshot available for free even if the PC is off.

**Verification.** GitHub Actions separates read-only CI from Pages deployment. Ruff checks Python, pytest exercises the pipeline and renderer, dbt checks the tables, Gitleaks scans history and pip-audit checks pinned packages against known advisories. A clean scan cannot rule out every secret or vulnerability.
