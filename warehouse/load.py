"""Open immutable feed envelopes and expose their contents to dbt."""

import csv
import hashlib
import io
import zipfile
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq
from google.protobuf.message import DecodeError
from google.transit import gtfs_realtime_pb2 as gtfs

from radar.feed import decode


def envelope(path: Path) -> tuple[bytes, int]:
    (row,) = pq.ParquetFile(path).read().to_pylist()
    body = row["payload"]
    if hashlib.sha256(body).hexdigest() != path.stem or row["sha256"] != path.stem:
        raise ValueError(f"Checksum mismatch: {path.name}")
    return body, row["received_utc"]


def live_file(path: Path, cache: Path) -> Path | None:
    out = cache / path.name
    if out.exists():
        return out
    body, received = envelope(path)
    try:
        batch = decode(body, received)
    except (ValueError, DecodeError):
        return None
    if not batch.rows:
        return None
    # Some unscheduled services have no GTFS route. Label their reported span.
    spans = {}
    for entity in gtfs.FeedMessage.FromString(body).entity:
        u = entity.trip_update
        if u.stop_time_update:
            spans[u.trip.trip_id] = (
                u.stop_time_update[0].stop_id,
                u.stop_time_update[-1].stop_id,
            )
    rows = []
    for r in batch.rows:
        origin, destination = spans[r.trip]
        rows.append(
            {
                **r.model_dump(),
                "origin": origin,
                "destination": destination,
                "feed_ts": batch.timestamp,
                "received": received,
                "snapshot": path.stem,
            }
        )
    tmp = out.with_suffix(".tmp")
    pq.write_table(pa.Table.from_pylist(rows), tmp, compression="zstd")
    tmp.replace(out)
    return out


def load(db: duckdb.DuckDBPyConnection, root: Path, work: Path) -> None:
    raw = root / "raw"
    cache = root / "decoded-v1"
    cache.mkdir(exist_ok=True)
    live = sorted((raw / "live").glob("date=*/*.parquet"))
    static = sorted((raw / "static").glob("date=*/*.parquet"))
    history = sorted((raw / "history").glob("date=*/*.parquet"))
    if not live or not static:
        raise FileNotFoundError("Waiting for both timetable and live data")
    files = [str(p) for item in live if (p := live_file(item, cache))]
    if not files:
        raise ValueError("No valid live arrivals")
    db.read_parquet(files).create("raw_live")
    # Use the newest timetable as the naming dictionary.
    body, _ = max(
        (envelope(p) for p in static if p.parent == static[-1].parent),
        key=lambda x: x[1],
    )
    with zipfile.ZipFile(io.BytesIO(body)) as z:
        for name in ("stops", "routes", "trips"):
            path = work / name
            path.write_bytes(z.read(name + ".txt"))
            db.read_csv(str(path), header=True, all_varchar=True, delimiter=",").create(
                "raw_" + name
            )
    path = work / "history.csv"
    fields = [
        "date",
        "train",
        "categorie",
        "origine_uic",
        "origine",
        "destination_uic",
        "destination",
        "train_supprime",
        "ordre",
        "gare_uic",
        "gare",
        "arrivee_prevue",
        "retard_arrivee_s",
        "arret_supprime",
        "passage_constate",
    ]
    with path.open("w", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields, extrasaction="ignore")
        writer.writeheader()
        for item in history:
            data, _ = envelope(item)
            reader = csv.DictReader(
                io.TextIOWrapper(io.BytesIO(data), encoding="utf-8-sig")
            )
            if not set(fields) <= set(reader.fieldnames or []):
                raise ValueError("Historical columns missing")
            writer.writerows(reader)
    db.read_csv(str(path), header=True, all_varchar=True, delimiter=",").create(
        "raw_history"
    )
