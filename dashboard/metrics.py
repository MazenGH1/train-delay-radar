"""One read-only DuckDB snapshot per dashboard refresh."""

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import duckdb

PARIS = ZoneInfo("Europe/Paris")


def metrics(path: Path, day: str) -> dict:
    with duckdb.connect(str(path), read_only=True) as db:
        db.execute("""create temp view calls as
          select f.*, l.line_name, s.station_name, s.latitude, s.longitude,
            f.scheduled_arrival at time zone 'Europe/Paris' as local_time
          from fact_stop_events f join dim_line l using(line_key)
          join dim_station s using(station_key)""")
        stamp = db.execute("select max(feed_time) from calls").fetchone()[0]
        if stamp is None:
            return {}
        db.execute(
            """create temp table recent as select * from calls
            where feed_time=? and estimated_arrival > feed_time - interval 60 minute
            and estimated_arrival <= feed_time""",
            [stamp],
        )
        kpi = db.execute("""select count(distinct (service_date,trip_id)),avg(delay_seconds)/60,
            100*avg(delayed_over_5min::int),count(distinct station_key) from recent""").fetchone()
        stations = db.execute("""select station_name,longitude,latitude,avg(delay_seconds)/60,count(*)
            from recent where longitude between -5.8 and 9.4 and latitude between 42 and 51.8
            group by station_key,station_name,longitude,latitude order by 4,1""").fetchall()
        db.execute(
            """create temp table today as select * from calls
            where local_time::date = cast(? as date) and scheduled_arrival <= ?""",
            [day, stamp],
        )
        lines = db.execute("""select line_name,avg(delay_seconds)/60,count(*) from today
          where line_name <> 'Unknown line' group by line_name
          having count(*)>=5 order by 2 desc,3 desc,1 limit 10""").fetchall()
        hours = db.execute("""select hour(local_time),avg(delay_seconds)/60,count(*)
            from today group by 1 order by 1""").fetchall()
        # Use the snapshot only to identify upcoming calls. The model never
        # receives delay estimates, actual arrivals or downstream information.
        future = db.execute(
            """select epoch(scheduled_arrival),station_key,station_name,line_name
            from calls where feed_time=? and scheduled_arrival>?
            and scheduled_arrival<=? + interval 2 hour""",
            [stamp, stamp, stamp],
        ).fetchall()
        return {
            "future": future,
            "stamp": stamp.astimezone(PARIS),
            "kpi": kpi,
            "stations": stations,
            "lines": lines,
            "hours": hours,
        }


def status(state: dict, stamp: datetime, now: float, interval: int = 120) -> str:
    if not state.get("received"):
        return "Waiting"
    if now - min(state["received"], state.get("feed_time", 0)) > max(interval * 3, 360):
        return "Feed stale"
    if now - stamp.timestamp() > max(900, interval * 2 + 600):
        return "Charts stale"
    return "Live"
