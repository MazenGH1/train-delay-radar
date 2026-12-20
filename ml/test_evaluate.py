import numpy as np

from ml.evaluate import metrics


def test_weighted_scores():
    y = np.array([0, 1])
    w = np.array([9, 1])
    baseline = metrics(y, w, np.array([0.05, 0.05]))
    assert baseline["roc_auc"] == 0.5 and baseline["0.1"]["alerts"] == 0
    assert np.isclose(baseline["brier"], (9 * 0.05**2 + 0.95**2) / 10)
    assert metrics(y, w, np.array([0.0, 1.0]))["0.1"]["f1"] == 1
