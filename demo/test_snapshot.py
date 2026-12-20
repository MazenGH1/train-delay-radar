"""Exercise the Pages renderer without external services or real-time data."""

from datetime import datetime

from metrics import PARIS
from render import page


def test_snapshot_disclosure_and_escaping():
    now = datetime(2026, 12, 20, 16, 30, tzinfo=PARIS)
    data = {
        "stamp": now,
        "stations": [],
        "lines": [("<script>bad()</script>", 7, 6)],
        "hours": [],
        "kpi": (1, 7, 100, 1),
        "future": [(now.timestamp() + 60, "x", "Test station", "Line")],
    }
    html = page(data, {}, "Live", now, static=True)
    for value in (
        "Periodic snapshot",
        "16:30 CET",
        "15:30 UTC",
        "Exploratory estimate",
        "Train Nomade",
        "ODbL 1.0",
        "snapshot.json",
        "Test station",
    ):
        assert value in html
    assert "<script>bad()" not in html
    assert "Live estimates" not in html
    assert "Health checked every minute" not in html
