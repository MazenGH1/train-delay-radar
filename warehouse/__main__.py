"""Build from a fixed input set, test privately, then publish in one rename."""

import argparse
import fcntl
import os
import shutil
import subprocess
import tempfile
import time
import traceback
from contextlib import chdir
from pathlib import Path

import duckdb

from .load import load

ROOT = Path("data")
TARGET = ROOT / "radar.duckdb"
MARTS = (
    "dim_station",
    "dim_line",
    "dim_date",
    "fact_stop_events",
    "fact_observed_arrivals",
    "arrivals",
    "observed_arrivals",
)


def preview() -> None:
    with duckdb.connect(str(TARGET), read_only=True) as db:
        db.sql("""select station_name, line_name, scheduled_paris, delay_seconds
          from arrivals order by feed_time desc, abs(epoch(scheduled_paris - (feed_time at time zone 'Europe/Paris'))), station_name, line_name limit 10""").show(
            max_width=180
        )
        db.sql("""select service_date,count(*) as calls,
            countif(station_name='Unknown station') as unnamed_stations,
            countif(line_name='Unknown line') as unnamed_lines
            from arrivals group by service_date order by service_date desc limit 7""").show()
        db.sql(
            "select count(*) as observed_arrivals from fact_observed_arrivals"
        ).show()


def transform(path: Path) -> None:
    subprocess.run(
        ["/opt/dbt/bin/dbt", "build", "--profiles-dir", "."],
        cwd="warehouse",
        env={**os.environ, "RADAR_DB": str(path.resolve())},
        check=True,
    )


def compare(first: Path, second: Path) -> None:
    assert second == first.with_name("second.duckdb")
    with chdir(first.parent), duckdb.connect(str(first), read_only=True) as db:
        db.execute("attach 'second.duckdb' as repeated (read_only)")
        for name in MARTS:
            # Only fixed model names are interpolated. EXCEPT ALL preserves duplicates.
            left = f"select * from main.{name}"
            right = f"select * from repeated.main.{name}"
            changed = db.sql(
                f"({left} except all {right}) union all ({right} except all {left}) limit 1"
            ).fetchall()
            if changed:
                raise ValueError(f"{name} changed on rebuild")
            print(
                name,
                db.sql(f"select count(*) from main.{name}").fetchall()[0][0],
                "rows identical",
            )


def build(verify: bool) -> None:
    with (
        (ROOT / "warehouse.lock").open("a") as lock,
        tempfile.TemporaryDirectory() as folder,
    ):
        fcntl.flock(lock, fcntl.LOCK_EX)
        work = Path(folder)
        first = work / "first.duckdb"
        second = work / "second.duckdb"
        with duckdb.connect(str(first)) as db:
            load(db, ROOT, work)
        transform(first)
        if verify:
            # Keep the first result and rebuild over existing tables, with inputs frozen.
            shutil.copyfile(first, second)
            transform(first)
            compare(first, second)
        tmp = TARGET.with_suffix(".pending")
        shutil.copyfile(first, tmp)
        tmp.replace(TARGET)
        print("Published", TARGET)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["serve", "build", "verify", "preview"])
    mode = parser.parse_args().mode
    if mode == "serve":
        while True:
            try:
                build(False)
            except (OSError, ValueError, duckdb.Error, subprocess.CalledProcessError):
                traceback.print_exc()
                time.sleep(30)
            else:
                time.sleep(600)
    elif mode == "preview":
        preview()
    else:
        build(mode == "verify")
