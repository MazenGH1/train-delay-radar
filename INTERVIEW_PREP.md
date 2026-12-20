# Train Delay Radar • interview guide

**Opening summary.** I built a local pipeline for French train updates. It keeps the original feed, resolves repeated estimates into one row per scheduled stop, and tests the warehouse before showing it in Streamlit. I also trained a simple delay model and published a scheduled demo. The main challenge was keeping estimates separate from observations.

Use the answers below as prompts. For a live walkthrough, open the [demo](https://mazengh1.github.io/train-delay-radar/), point out the timestamp, and pick a station. Then show [one SQL transformation](warehouse/models/intermediate/int_latest_calls.sql) and the [evaluation report](docs/model-metrics.json).

## 1. What happens when SNCF updates a train?

Python downloads a network snapshot. The producer sends the original bytes to Redpanda. The consumer archives them, checks arrival fields and updates rolling statistics. A separate process builds DuckDB with dbt. Streamlit reads the latest successful warehouse and the ingestion health file.

## 2. Why use Redpanda if a cron job can download a file?

A timer answers when to download. A broker remembers which messages are waiting and which ones were processed. I wanted to test recovery after an interruption. At this scale a scheduled file download is a reasonable simpler alternative. My producer and consumer still share one process.

## 3. What did your restart test actually prove?

I stopped the broker with one pending message at offset 2. After restart the consumer processed that message, committed position 3 and caught up. I checked the stored bytes against the broker. The broker kept its disk. This test says nothing about recovering a lost disk or an outage longer than retention.

## 4. How do you handle duplicates?

An identical payload uses the same checksum filename on the same UTC day. For analytics, a service date, trip, station and scheduled arrival identify a call. I rank updates by freshness and keep the latest. In the fixture test 94 estimates became 47 calls, and a corrected delay survived. If the scheduled time changes, that can create a different key.

## 5. Why store the original messages in Parquet?

I can change the parser and replay the bytes later. Parquet compresses them and stores the receipt time and checksum alongside them. The trade-off is that SQL cannot see the arrival fields until Python decodes the binary payload.

## 6. Does a skipped record mean the pipeline failed?

No. In one snapshot, 1,667 first updates had only departures, 87 stops were explicitly skipped and 32 trips were cancelled. Another six later stops lacked usable arrival data. Together these made 1,792 exclusions. The pipeline tracks validation failures separately. A negative delay is valid when a train is early.

## 7. What does one fact row represent?

One scheduled stop for one service. A train that calls at ten stations can produce ten facts. The station, line and date dimensions describe each event. This distinction matters because a stop-weighted average gives more influence to trains that make more stops.

## 8. Why keep historical observations separate?

SNCF might predict a 15-minute delay that eventually becomes eight minutes. Both numbers are useful, but they answer different questions. The live fact keeps the latest usable estimate. The historical fact uses recorded passages and excludes cancellations. Adding both tables together could count a stop twice.

## 9. What does dbt add, and how did you test it?

I split the SQL into staging, intermediate and mart models. dbt runs them in dependency order and checks keys, relationships and business rules. I also froze the inputs, built twice and compared all seven outputs using EXCEPT ALL in both directions. That catches changed values and extra copies even when row counts match.

## 10. How do you know the dashboard is fresh?

I compare the last ingestion time and the chart snapshot time. Downloads normally run every two minutes. Warehouse builds run about every ten. The health endpoint flags a stale feed, and the dashboard pauses risk estimates for stale inputs. For a full diagnosis I also check broker lag and warehouse logs.

## 11. How did you handle the days when collection was offline?

A broker offset expired during the December 18–20 gap. I downloaded published daily archives to recover observed arrivals for the historical study. I could not recover the sequence of live estimates that would have been seen during the outage. I did not count missing data as on-time trains.

## 12. How did you avoid teaching the model the answer?

I trained on December 6–15, left out December 16 and tested on December 17–19, 2026. Both the service date and scheduled local date must belong to the same split. Training arrivals had to occur before the buffer. I fitted the encoder on training data only and used station, scheduled hour and weekday. Final delay defines the label. I left out rolling delay because I couldn't reconstruct its availability at prediction time.

## 13. Did the model beat the baseline?

Yes for ranking and probability error. The baseline assigned every stop the training late rate of 7.26%. On 463,390 held-out arrivals, ROC-AUC rose from 0.500 to 0.742 and Brier score fell from 0.07124 to 0.06614. At the 10% cutoff, precision was only 17.93% and recall was 51.74%. I would use this for exploration. At 50%, recall fell to 0.25%.

## 14. What happens when you push to GitHub?

CI checks history, dependencies, Python style, tests and a dbt build on a sample. A separate scheduled workflow builds static HTML and downloadable data from one fresh snapshot. Pages can run while my computer is off. Its next-hour estimates refer to the displayed generation time, so I would always show that timestamp.

## 15. What would you change at 100 times the volume?

First measure where time is going using broker lag, file counts and build duration. If processing falls behind, separate the clients and distribute work by a stable key. The current producer sends whole network snapshots, so adding consumers alone won't split one message. I would compact small files and rebuild only changed date partitions, checking them against a full rebuild. I haven't load-tested that design.

---

**Evidence to keep handy.** [Restart results](docs/OPERATIONS.md#local-test-on-december-18-2026) · [Warehouse fixture](warehouse/test_build.py) · [Training split](ml/features.py) · [Model limitations](docs/MODEL_CARD.md) · [CI runs](https://github.com/MazenGH1/train-delay-radar/actions/workflows/ci.yml)
