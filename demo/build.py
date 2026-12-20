"""Download one GTFS update and its schedule, test the warehouse, render static HTML."""

import json
import tempfile
import time
from datetime import datetime
from pathlib import Path

import duckdb
from metrics import PARIS, metrics, status
from render import page

from radar.pipeline import process
from radar.sources import LIVE, fetch, reference
from radar.storage import atomic
from warehouse.__main__ import transform
from warehouse.load import load


def build(root: Path, site: Path) -> None:
    reference(root)
    response = fetch(LIVE)
    if not response:
        raise RuntimeError("No SNCF response")
    state = process(root, response[0], int(time.time()))
    if not state["arrivals"]:
        raise ValueError("No arrivals. Keep the previous deployment.")
    path = root / "snapshot.duckdb"
    with duckdb.connect(str(path)) as db:
        load(db, root, root)
    transform(path)
    now = datetime.now(PARIS)
    data = metrics(path, now.date().isoformat())
    if status(state, data["stamp"], now.timestamp()) != "Live":
        raise ValueError("Stale SNCF response. Keep the previous deployment.")
    fragment = page(data, state, "Live", now, static=True)
    html = f"""<!doctype html><html lang="en"><head><meta charset="utf-8">
    <meta name="viewport" content="width=device-width, initial-scale=1">
    <title>Train Delay Radar · Periodic snapshot</title>
    <style>body{{background:#f2f5f8;margin:0 auto;padding:0 3vw 32px;max-width:1320px}}</style>
    </head><body>{fragment}</body></html>"""
    with duckdb.connect(str(path), read_only=True) as db:
        calls = db.execute("""select f.event_key,f.trip_id,f.station_key,s.station_name,
            s.latitude,s.longitude,l.line_name,f.scheduled_arrival,f.estimated_arrival,
            f.delay_seconds from fact_stop_events f join dim_station s using(station_key)
            join dim_line l using(line_key) order by f.event_key""")
        fields = [c[0] for c in calls.description]
        records = [dict(zip(fields, row, strict=True)) for row in calls.fetchall()]
    export = {
        "licence": "https://opendatacommons.org/licenses/odbl/1-0/",
        "source": "SNCF Voyageurs — https://transport.data.gouv.fr/datasets/horaires-sncf",
        "generated": now.isoformat(),
        "feed_time": data["stamp"].isoformat(),
        "calls": records,
    }
    atomic(
        site / "snapshot.json",
        json.dumps(export, default=str, allow_nan=False).encode(),
    )
    atomic(site / "index.html", html.encode())
    print("Published locally", len(records), "stop estimates at", now.isoformat())


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        build(Path(folder), Path("data/site"))
