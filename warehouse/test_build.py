"""Offline test with recorded SNCF trips and a simulated later correction."""

import io
import zipfile
from pathlib import Path

import duckdb
from google.transit import gtfs_realtime_pb2 as gtfs

from radar.storage import archive
from warehouse.__main__ import transform
from warehouse.load import load


def test_latest_estimate(tmp_path: Path) -> None:
    fixtures = Path("tests/fixtures")
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        for table in ("trips", "stops", "routes"):
            z.writestr(table + ".txt", (fixtures / (table + ".csv")).read_bytes())
    raw = (fixtures / "sncf.pb").read_bytes()
    feed = gtfs.FeedMessage.FromString(raw)
    ts = feed.header.timestamp
    archive(tmp_path, "static", buf.getvalue(), ts)
    archive(tmp_path, "live", raw, ts)
    # A correction changes the estimate but preserves the scheduled instant.
    feed.header.timestamp += 120
    arrival = feed.entity[0].trip_update.stop_time_update[1].arrival
    arrival.delay += 301
    arrival.time += 301
    archive(tmp_path, "live", feed.SerializeToString(), ts + 120)
    path = tmp_path / "test.duckdb"
    with duckdb.connect(str(path)) as db:
        load(db, tmp_path, tmp_path)
    transform(path)
    with duckdb.connect(str(path), read_only=True) as db:
        assert db.sql("select count(*) from raw_live").fetchall() == [(94,)]
        assert db.sql("select count(*) from arrivals").fetchall() == [(47,)]
        assert db.sql("select count(*) from fact_observed_arrivals").fetchall() == [
            (0,)
        ]
        assert db.sql("""select delay_seconds,delayed_over_5min from arrivals
              where station_name='Sarrebruck' and line_name='Paris - Francfort Route Sud'
              and delay_seconds=301""").fetchall() == [(301, True)]
