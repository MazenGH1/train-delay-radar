"""Frozen holdout comparison and publication of evaluated coefficients."""

import json

import duckdb
import numpy as np
from sklearn.metrics import (
    brier_score_loss,
    precision_recall_fscore_support,
    roc_auc_score,
)

from ml.baseline import ALERT, rate
from ml.features import END, TEST, coverage, samples
from ml.score import probability
from ml.train import MODELS, train


def metrics(y: np.ndarray, w: np.ndarray, p: np.ndarray) -> dict:
    result = {
        "roc_auc": float(roc_auc_score(y, p, sample_weight=w)),
        "brier": float(brier_score_loss(y, p, sample_weight=w)),
    }
    for threshold in (ALERT, 0.5):
        alerts = p >= threshold
        precision, recall, f1, _ = precision_recall_fscore_support(
            y, alerts, average="binary", sample_weight=w, zero_division=0
        )
        result[str(threshold)] = {
            "precision": float(precision),
            "recall": float(recall),
            "f1": float(f1),
            "alerts": int(w[alerts].sum()),
        }
    return result


def evaluate(db: duckdb.DuckDBPyConnection, model: dict) -> dict:
    x, y, w = samples(db, False)
    p = np.array([probability(model, *row) for row in x])
    return {
        "version": model["version"],
        "train_count": model["train_count"],
        "train_rate": model["baseline"],
        "test_start": str(TEST),
        "end_exclusive": str(END),
        "test_count": int(w.sum()),
        "test_rate": rate(y, w),
        "daily_observations": coverage(db),
        "unseen_station_calls": int(
            w[~np.isin(x[:, 0], list(model["weights"]["station"]))].sum()
        ),
        "baseline": metrics(y, w, np.full(len(y), model["baseline"])),
        "model": metrics(y, w, p),
        "importance": model["importance"],
    }


if __name__ == "__main__":
    with duckdb.connect("data/radar.duckdb", read_only=True) as db:
        model = train(db)
        report = evaluate(db, model)
    text = json.dumps(report, indent=2, allow_nan=False)
    print(text)
    (MODELS / (model["version"] + ".metrics.json")).write_text(text)
    tmp = MODELS / "current.tmp"
    tmp.write_text(json.dumps(model, allow_nan=False))
    tmp.replace(MODELS / "current.json")
