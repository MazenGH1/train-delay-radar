import json
from datetime import datetime

from metrics import PARIS
from risk import panel, upcoming


def test_future_only_and_stale_guard(tmp_path):
    now = datetime(2026, 12, 20, 10, 0, tzinfo=PARIS)
    model = {
        "intercept": 0,
        "weights": {"hour": {"11": 1}, "station": {}, "weekday": {}},
        "importance": {"station": 0, "hour": 1, "weekday": 0},
        "version": "test",
    }
    rows = [
        (now.timestamp() + delta, "11", "A<script>", "B")
        for delta in (-1, 0, 1, 3600, 3601)
    ]
    scored = upcoming(rows, model, now.timestamp())
    assert len(scored) == 2 and scored[0][1] == "11:00" and scored[1][0] == 0.5
    path = tmp_path / "current.json"
    assert "unavailable" in panel(rows, now, "Live", path)
    path.write_text(json.dumps(model))
    assert "paused" in panel(rows, now, "Feed stale", path)
    html = panel(rows, now, "Live", path)
    assert "73.1%" in html and "<script>" not in html
