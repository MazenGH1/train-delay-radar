# Train Delay Radar • model card

**lr-v1-2026-12-16-c91094477787** is a regularized logistic regression for one scheduled station arrival. It estimates the probability of arriving strictly more than 300 seconds late, conditional on a recorded arrival. It cannot predict cancellations.

![Local next-hour estimates and feature contributions](screenshots/model.png)

## What the model knows

The inputs are the station UIC code, scheduled hour and ISO weekday in Paris time. The encoder learns one indicator per category. The regression adds the corresponding coefficients to an intercept and converts that sum to a probability. Unseen categories add zero. Only two test calls had unseen stations. Identical feature rows receive identical scores, even across trains.

The chart shows the mean absolute deviation of each feature's coefficient from its training-weighted average in log-odds units. Station contributes most on this sample. The bars measure typical influence in the fitted model, not causation or a percentage of accuracy.

## Evaluation design

[Train Nomade](https://trainnomade.fr/donnees/retards-trains/) archives SNCF updates under ODbL 1.0. Local live collection stopped between December 18 and 20, 2026. A broker offset had already expired on restart. We backfilled the daily historical files from December 6–19. The local live gap remains. All fourteen dates have observations, but feed outages, missing stops and unavailable services can still bias the sample. Missing intervals do not count as punctual trains.

- Use observed passages with valid arrival delays. Exclude cancelled services, skipped stops and forecast-only entries. The publisher's flag is a proxy for observation, not an independent audit.
- Train on December 6–15, skip December 16 and test on December 17–19, 2026. Both service day and local scheduled date must fall within the same split. The extra day separates overnight services and permits a publication lag. Training outcomes must precede the buffer. This is a retrospective split, not proof of exactly when historical corrections were available.
- Delay defines the label only. Live estimates and recent delay features are excluded because daily files cannot reconstruct what was known at prediction time. Route identifiers also differ between sources.
- Fit the encoder, model and constant baseline only on training data. Identical feature and label combinations are grouped with frequency weights. Every stop counts once in the scores. Stops from one train are correlated.
- The dashboard filters known calls scheduled in the next 60 minutes from the latest warehouse feed. Scoring uses only schedule attributes. This test evaluates scheduled calls in the archive, not which ones were visible to the live feed an hour beforehand. No live prospective validation has been performed.

## Results

Training included 1,467,290 stops with 7.26% late. Testing included 463,390 with 7.72% late. The naive forecast always assigns the training rate. The 10% alert cutoff was fixed before fitting as a demonstration. It is not optimized for operations.

| Predictor | Cutoff | Alerts | Precision | Recall | F1 | ROC-AUC | Brier ↓ |
|---|---:|---:|---:|---:|---:|---:|---:|
| Constant | 10% or 50% | 0 | 0* | 0 | 0 | 0.5000 | 0.07124 |
| Logistic regression | 10% | 103,204 | 0.1793 | 0.5174 | 0.2663 | 0.7416 | 0.06614 |
| Logistic regression | 50% | 129 | 0.6977 | 0.0025 | 0.0050 | 0.7416 | 0.06614 |

*Precision is undefined without alerts. The scoring code reports zero by convention.*

Ranking improved and average squared probability error fell about 7.2% relative to baseline. At 10%, roughly 82% of alerts were false positives. At 50% nearly all late stops were missed. Use these estimates for exploration. A three-day holdout gives little evidence about future months, unusual disruptions or seasonality. The dashboard lists the highest scores even if none cross 10%.

## Reproduction

After the archive backfill, run `make train`. It builds the isolated trainer, fits the model, evaluates it and publishes JSON coefficients to data/models/current.json only after successful scoring. The versioned JSON and metric report remain in data/models, outside Git. The version uses the training cutoff and a fingerprint of the parameters. The standard-library scorer is checked against scikit-learn over the training combinations. See [the recorded report](model-metrics.json) for exact values and daily counts.

For an empty local installation first collect the reference timetable and a live snapshot, then load the fixed archive dates. This downloads several hundred MB. The ingestion command skips already archived dates. Check every date against the report before comparing runs.

```powershell
docker compose up --build -d
6..19 | ForEach-Object {
    $day = "2026-12-{0:D2}" -f $_
    docker compose exec -T radar python -m radar history --day $day
    if ($LASTEXITCODE -ne 0) { throw "Archive unavailable for $day" }
    Start-Sleep -Seconds 3
}
make dbt
make train
```

Open [the dashboard](http://localhost:8501) and scroll to the next-hour estimates. The scorer pauses on stale data. Run `make test` and `make lint` for the whole project. This version uses fixed calendar dates, with no automatic retraining.
