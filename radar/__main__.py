import argparse
import json
import os
import time
from datetime import UTC, date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

from apscheduler.schedulers.background import BackgroundScheduler
from confluent_kafka import Consumer, Producer
from confluent_kafka.admin import AdminClient, NewTopic

from .pipeline import DLQ, TOPIC, consume, process, publish
from .sources import LIVE, fetch, reference
from .storage import atomic

ROOT = Path(os.getenv("RADAR_DATA", "data"))
INTERVAL = max(120, int(os.getenv("POLL_SECONDS", "120")))


def health(root: Path) -> dict:
    file = root / "health.json"
    state = json.loads(file.read_bytes()) if file.exists() else {}
    state["stale"] = time.time() - state.get("feed_time", 0) > max(360, 3 * INTERVAL)
    return state


class Health(BaseHTTPRequestHandler):
    def do_GET(self) -> None:
        if self.path != "/health":
            self.send_error(404)
            return
        state = health(ROOT)
        self.send_response(503 if state["stale"] else 200)
        self.send_header("Content-Type", "application/json")
        self.end_headers()
        self.wfile.write(json.dumps(state).encode())

    def log_message(self, *args: object) -> None:
        pass


def initial_delay() -> float:
    """Respect the previous download when starting a new scheduler."""
    cache = ROOT / "latest.pb"
    if not cache.exists():
        return 0
    return max(0, min(INTERVAL, cache.stat().st_mtime + INTERVAL - time.time()))


def poll(producer: Producer | None = None) -> None:
    cache = ROOT / "latest.pb"
    # The scheduler already spaces requests by start time. Checking file age
    # again would count download time twice and skip every other poll.
    if producer is None and initial_delay():
        body = cache.read_bytes()
        received = int(cache.stat().st_mtime)
    else:
        response = fetch(LIVE)
        if not response:
            return
        body, _ = response
        received = int(time.time())
        atomic(cache, body)
    if producer is None:
        process(ROOT, body, received)
    else:
        publish(producer, TOPIC, body, received)


def run() -> None:
    config = {
        "bootstrap.servers": os.getenv("BROKER", "broker:9092"),
        "message.max.bytes": 16000000,
    }
    admin = AdminClient(config)
    topics = admin.list_topics(timeout=20).topics
    for name in (TOPIC, DLQ):
        if name not in topics:
            topic = NewTopic(
                name,
                1,
                1,
                config={"max.message.bytes": "16000000", "retention.ms": "86400000"},
            )
            admin.create_topics([topic])[name].result(timeout=20)
    producer = Producer(
        {**config, "enable.idempotence": True, "delivery.timeout.ms": 30000}
    )
    consumer = Consumer(
        {
            **config,
            "group.id": "radar-storage-v1",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
        }
    )
    Thread(
        target=ThreadingHTTPServer(("0.0.0.0", 8000), Health).serve_forever, daemon=True
    ).start()
    scheduler = BackgroundScheduler(timezone="Europe/Paris")
    now = datetime.now(UTC)
    scheduler.add_job(
        poll,
        "interval",
        seconds=INTERVAL,
        args=[producer],
        next_run_time=now + timedelta(seconds=initial_delay()),
    )
    scheduler.add_job(reference, "interval", days=1, args=[ROOT], next_run_time=now)
    scheduler.add_job(
        lambda: reference(ROOT, date.today() - timedelta(days=1)),
        "cron",
        hour=14,
        minute=15,
    )
    scheduler.start()
    consume(ROOT, consumer, producer)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["run", "replay", "live", "history", "static"])
    parser.add_argument("--day", type=date.fromisoformat)
    args = parser.parse_args()
    if args.mode == "run":
        run()
    elif args.mode == "replay":
        process(ROOT / "demo", Path("tests/fixtures/sncf.pb").read_bytes(), 1797620050)
    elif args.mode == "live":
        poll()
    elif args.mode == "history":
        if not args.day:
            parser.error("Pass --day YYYY-MM-DD")
        reference(ROOT, args.day)
    else:
        reference(ROOT)
