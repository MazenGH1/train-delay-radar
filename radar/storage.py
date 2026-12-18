"""Immutable raw files and a small, disposable rolling state store."""

import hashlib
import json
import os
import sqlite3
from datetime import UTC, datetime
from pathlib import Path
from uuid import uuid4

import pyarrow as pa
import pyarrow.parquet as pq

from .feed import Batch


def atomic(path: Path, body: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix("." + uuid4().hex)
    tmp.write_bytes(body)
    os.replace(tmp, path)


def archive(
    root: Path, source: str, body: bytes, received: int, day: str | None = None
) -> str:
    digest = hashlib.sha256(body).hexdigest()
    date = day or datetime.fromtimestamp(received, UTC).date().isoformat()
    path = root / "raw" / source / f"date={date}" / f"{digest}.parquet"
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix("." + uuid4().hex)
        pq.write_table(
            pa.table(
                {"payload": [body], "received_utc": [received], "sha256": [digest]}
            ),
            tmp,
            compression="zstd",
        )
        os.replace(tmp, path)
    return digest


def roll(root: Path, batch: Batch) -> dict:
    # Each poll may repeat a stop. Keep only the newest estimate per call.
    db = sqlite3.connect(root / "rolling.db")
    try:
        with db:
            db.execute("""CREATE TABLE IF NOT EXISTS calls
              (day TEXT,trip TEXT,station TEXT,scheduled INTEGER,line TEXT,
               eta INTEGER,delay INTEGER,seen INTEGER, PRIMARY KEY(day,trip,station,scheduled))""")
            db.executemany(
                """INSERT INTO calls VALUES (?,?,?,?,?,?,?,?)
              ON CONFLICT DO UPDATE SET eta=excluded.eta,delay=excluded.delay,seen=excluded.seen
              WHERE excluded.seen>=calls.seen""",
                [
                    (
                        r.day,
                        r.trip,
                        r.station,
                        r.eta - r.delay,
                        r.line,
                        r.eta,
                        r.delay,
                        batch.timestamp,
                    )
                    for r in batch.rows
                ],
            )
            now = max(
                batch.timestamp,
                db.execute("SELECT max(seen) FROM calls").fetchone()[0] or 0,
            )
            db.execute("DELETE FROM calls WHERE eta<=?", (now - 3600,))
            out = {"as_of": now, "windows": []}
            for minutes in (30, 60):
                for kind in ("station", "line"):
                    # Count a train once per group, using its most recent arrival.
                    result = db.execute(
                        """WITH ranked AS (
                      SELECT CASE WHEN ?='station' THEN station ELSE line END AS name,
                      delay, row_number() OVER (PARTITION BY day,trip,
                      CASE WHEN ?='station' THEN station ELSE line END ORDER BY eta DESC,station) AS n
                      FROM calls WHERE eta>? AND eta<=?)
                      SELECT name,count(*),round(avg(delay),2),avg(delay>300)
                      FROM ranked WHERE n=1 GROUP BY name""",
                        (kind, kind, now - minutes * 60, now),
                    )
                    out["windows"].extend(
                        {
                            "minutes": minutes,
                            "group": kind,
                            "name": name,
                            "trains": n,
                            "mean_seconds": mean,
                            "late_share": share,
                        }
                        for name, n, mean, share in result
                    )
        atomic(root / "rolling.json", json.dumps(out).encode())
        return out
    finally:
        db.close()
