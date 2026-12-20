"""Constant late probability learned exclusively from the training period."""

import duckdb
import numpy as np

from ml.features import samples

# Fix the demonstration alert threshold before evaluating either model.
ALERT = 0.10


def rate(y: np.ndarray, weights: np.ndarray) -> float:
    return float(np.average(y, weights=weights))


if __name__ == "__main__":
    with duckdb.connect("data/radar.duckdb", read_only=True) as db:
        _, y, w = samples(db, True)
        print(f"Constant risk: {rate(y, w):.6%} over {w.sum()} calls")
