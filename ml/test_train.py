import json

import numpy as np

from ml.score import probability
from ml.train import fit


def test_export_and_unseen_category():
    x = np.array([["A", "8", "1"], ["B", "8", "1"]])
    model = json.loads(json.dumps(fit(x, np.array([1, 0]), np.array([6, 6]))))
    assert (
        probability(model, "A", 8, 1)
        > probability(model, "new", 8, 1)
        > probability(model, "B", 8, 1)
    )
    assert model["importance"]["station"] > model["importance"]["hour"]
