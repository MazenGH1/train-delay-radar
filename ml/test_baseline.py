import numpy as np

from ml.baseline import rate


def test_rate_counts_calls_not_groups():
    assert rate(np.array([0, 1]), np.array([9, 1])) == 0.1
