import json
import time
from collections.abc import Callable
from pathlib import Path

from confluent_kafka import Consumer, Producer
from google.protobuf.message import DecodeError

from .feed import decode
from .storage import archive, atomic, roll

TOPIC = "sncf.raw"
DLQ = "sncf.invalid"


def publish(producer: Producer, topic: str, body: bytes, received: int) -> None:
    failures = []
    producer.produce(
        topic,
        value=body,
        key=str(received),
        on_delivery=lambda err, msg: failures.append(err) if err else None,
    )
    if producer.flush(35) or failures:
        raise RuntimeError(f"Delivery failed: {failures}")


def process(
    root: Path, body: bytes, received: int, dead: Callable[[bytes], None] | None = None
) -> dict:
    digest = archive(root, "live", body, received)
    try:
        batch = decode(body, received)
    except (DecodeError, ValueError) as exc:
        errors = [{"reason": str(exc)[:300]}]
        batch = None
    else:
        errors = batch.errors
        roll(root, batch)
    if errors:
        # Keep a reference to the original file instead of duplicating a large payload.
        report = json.dumps(
            {
                "sha256": digest,
                "received": received,
                "count": len(errors),
                "examples": errors[:50],
            }
        ).encode()
        atomic(root / "invalid" / f"{digest}.json", report)
        if dead:
            dead(report)
    status = {
        "received": received,
        "feed_time": batch.timestamp if batch else 0,
        "arrivals": len(batch.rows) if batch else 0,
        "failed": len(errors),
        "skipped": batch.skipped if batch else 0,
        "skip_reasons": batch.skip_reasons if batch else {},
        "sha256": digest,
    }
    atomic(root / "health.json", json.dumps(status).encode())
    print(json.dumps(status), flush=True)
    return status


def consume(
    root: Path, consumer: Consumer, producer: Producer, once: bool = False
) -> None:
    consumer.subscribe([TOPIC])
    deadline = time.monotonic() + 25
    try:
        while True:
            msg = consumer.poll(1)
            if msg is None:
                if once and time.monotonic() > deadline:
                    raise TimeoutError("No message received")
                continue
            if msg.error():
                raise RuntimeError(str(msg.error()))
            # Only acknowledge after durable storage and any DLQ publication.
            received = int(msg.key())
            process(
                root,
                msg.value(),
                received,
                lambda b, timestamp=received: publish(producer, DLQ, b, timestamp),
            )
            consumer.commit(message=msg, asynchronous=False)
            print(
                json.dumps(
                    {
                        "partition": msg.partition(),
                        "processed_offset": msg.offset(),
                        "next_offset": msg.offset() + 1,
                    }
                ),
                flush=True,
            )
            if once:
                return
    finally:
        consumer.close()
