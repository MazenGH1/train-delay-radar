"""Fit one logistic regression and export coefficients, without pickle."""

import hashlib
import json
import warnings
from pathlib import Path

import duckdb
import numpy as np
import sklearn
from sklearn.exceptions import ConvergenceWarning
from sklearn.linear_model import LogisticRegression
from sklearn.preprocessing import OneHotEncoder

from ml.baseline import rate
from ml.features import FEATURES, GAP, START, samples
from ml.score import probability

MODELS = Path("data/models")


def fit(x: np.ndarray, y: np.ndarray, w: np.ndarray) -> dict:
    encoder = OneHotEncoder(handle_unknown="ignore")
    encoded = encoder.fit_transform(x)
    clf = LogisticRegression(max_iter=1500, tol=1e-6, alpha=10.0)
    with warnings.catch_warnings():
        warnings.simplefilter("error", ConvergenceWarning)
        clf.fit(encoded, y, sample_weight=w)
    weights = {}
    importance = {}
    offset = 0
    for i, (name, levels) in enumerate(zip(FEATURES, encoder.categories_, strict=True)):
        coefs = clf.coef_[0, offset : offset + len(levels)]
        weights[name] = dict(zip(levels.tolist(), coefs.tolist(), strict=True))
        # Typical magnitude of this feature's log-odds contribution on training stops.
        values = coefs[np.searchsorted(levels, x[:, i])]
        center = np.average(values, weights=w)
        importance[name] = float(np.average(abs(values - center), weights=w))
        offset += len(levels)
    result = {
        "weights": weights,
        "intercept": float(clf.intercept_[0]),
        "importance": importance,
        "baseline": rate(y, w),
        "train_count": int(w.sum()),
        "start": str(START),
        "end_exclusive": str(GAP),
        "sklearn": sklearn.__version__,
    }
    expected = clf.predict_proba(encoded)[:, 1]
    actual = [probability(result, *row) for row in x]
    np.testing.assert_allclose(actual, expected, atol=1e-12)
    return result


def train(db: duckdb.DuckDBPyConnection) -> dict:
    result = fit(*samples(db, True))
    digest = hashlib.sha256(json.dumps(result, sort_keys=True).encode()).hexdigest()[
        :12
    ]
    result["version"] = f"lr-v1-{GAP}-{digest}"
    MODELS.mkdir(parents=True, exist_ok=True)
    path = MODELS / (result["version"] + ".json")
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(result, sort_keys=True))
    tmp.replace(path)
    print("Saved", path, result["importance"], flush=True)
    return result


if __name__ == "__main__":
    with duckdb.connect("data/radar.duckdb", read_only=True) as db:
        train(db)
