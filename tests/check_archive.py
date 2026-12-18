"""Read a range of offsets without joining or advancing the storage group."""

import hashlib
import sys
from datetime import UTC, datetime
from pathlib import Path

import pyarrow.parquet as pq
from confluent_kafka import Consumer, TopicPartition


def verify(start: int, end: int) -> None:
    if not 0 <= start < end:
        raise ValueError("Provide the first offset and the exclusive end offset")
    client = Consumer(
        {
            "bootstrap.servers": "broker:9092",
            "group.id": "archive-check",
            "enable.auto.commit": False,
        }
    )
    try:
        client.assign([TopicPartition("sncf.raw", 0, start)])
        for offset in range(start, end):
            message = client.poll(15)
            if message is None or message.error() or message.offset() != offset:
                raise RuntimeError(f"Could not read offset {offset}")
            day = datetime.fromtimestamp(int(message.key()), UTC).date()
            digest = hashlib.sha256(message.value()).hexdigest()
            folder = Path("data/raw/live") / f"date={day}"
            path = folder / f"{digest}.parquet"
            rows = pq.ParquetFile(path).read().to_pylist()
            if (
                len(rows) != 1
                or rows[0]["payload"] != message.value()
                or rows[0]["sha256"] != digest
            ):
                raise ValueError(f"Archive mismatch at offset {offset}")
            print(offset, day, digest)
    finally:
        client.close()


if __name__ == "__main__":
    verify(int(sys.argv[1]), int(sys.argv[2]))
