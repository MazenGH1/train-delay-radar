from datetime import datetime
from pathlib import Path

import duckdb
from metrics import PARIS, metrics, status
from render import color, hourly, ranking, station_map


def test_time_windows_and_counts(tmp_path: Path) -> None:
    path = tmp_path / "tiny.duckdb"
    with duckdb.connect(str(path)) as db:
        db.execute("""create table dim_station as select 1 station_key,'Bayon' station_name,48 latitude,6 longitude;
          create table dim_line as select 2 line_key,'Nancy' line_name;
          create table fact_stop_events as
          select 1 station_key,2 line_key,date '2026-01-03' service_date,
          n//2 trip_id, timestamptz '2026-01-03 10:00:00+00' - age * interval 1 minute feed_time,
          timestamptz '2026-01-03 10:00:00+00' - mins * interval 1 minute estimated_arrival,
          estimated_arrival - delay_seconds * interval 1 second scheduled_arrival,
          delay_seconds,delay_seconds>300 delayed_over_5min
          from (values (0,0,10,300),(1,0,15,360),(2,0,60,0),(3,1,20,0),(4,0,5,0),(5,0,-10,0)) t(n,age,mins,delay_seconds)""")
    data = metrics(path, "2026-01-03")
    assert data["kpi"] == (2, 11 / 3, 100 * (1 / 3), 1)
    assert data["lines"] == [("Nancy", 2.2, 5)]
    assert data["hours"] == [(10, 2.2, 5)]
    assert data["stations"][0][-1] == 3
    assert not metrics(path, "2026-01-04")["lines"]


def test_staleness() -> None:
    t = datetime.now(PARIS)
    now = t.timestamp()
    assert status({}, t, now) == "Waiting"
    state = {"received": now, "feed_time": now}
    assert status(state, t, now) == "Live"
    assert status(state, t, now + 361) == "Feed stale"
    assert (
        status(state, datetime.fromtimestamp(now - 901, PARIS), now) == "Charts stale"
    )


def test_safe_labels_and_thresholds() -> None:
    assert "<script>" not in ranking([("<script>", 10, 6)])
    assert "<script>" not in station_map([("<script>", 2, 45, 2, 4)])
    assert color(5) != color(5.1) == color(15) != color(15.1)
    assert "No scheduled" in hourly([])
    assert "No recent" in station_map([])
