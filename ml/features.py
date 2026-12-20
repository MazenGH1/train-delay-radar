"""Fixed calendar split using only schedule attributes."""

from datetime import date, timedelta

import duckdb
import numpy as np

START = date(2026, 12, 6)
GAP = date(2026, 12, 16)
TEST = GAP + timedelta(days=1)
END = date(2026, 12, 20)
FEATURES = ("station", "hour", "weekday")


def samples(db: duckdb.DuckDBPyConnection, training: bool) -> tuple:
    start, end = (START, GAP) if training else (TEST, END)
    # Keep overnight trips together. Training outcomes must precede the buffer.
    rows = db.execute(
        """
        with stops as (
            select station_key, service_date,
                   scheduled_arrival at time zone 'Europe/Paris' as local_time,
                   (scheduled_arrival + delay_seconds * interval 1 second)
                       at time zone 'Europe/Paris' as arrived,
                   delay_seconds > 300 as late
            from fact_observed_arrivals
        )
        select station_key, hour(local_time), isodow(local_time), late, count(*)
        from stops
        where service_date>=? and service_date<?
          and local_time>=? and local_time<?
          and (not ? or arrived<?)
        group by all order by all
        """,
        [start, end, start, end, training, end],
    ).fetchall()
    if not rows:
        raise ValueError(f"No observations in split starting {start}")
    # Identical feature/label combinations share a row, weighted by stop count.
    x = np.array([r[:3] for r in rows], dtype=str)
    y = np.array([r[3] for r in rows], dtype=int)
    weights = np.array([r[4] for r in rows], dtype=int)
    return x, y, weights


def coverage(db: duckdb.DuckDBPyConnection) -> dict:
    counts = dict(
        db.execute(
            "select service_date,count(*) from fact_observed_arrivals where service_date>=? and service_date<? group by 1",
            [START, END],
        ).fetchall()
    )
    days = [START + timedelta(days=i) for i in range((END - START).days)]
    return {str(d): counts.get(d, 0) for d in days}


if __name__ == "__main__":
    with duckdb.connect("data/radar.duckdb", read_only=True) as db:
        print(coverage(db))
        for training in (True, False):
            print("Train" if training else "Test", samples(db, training)[2].sum())
