import json
from pathlib import Path

import pyarrow.parquet as pq
import pytest
from confluent_kafka import Consumer, Producer
from google.transit import gtfs_realtime_pb2 as g

from radar.__main__ import health
from radar.feed import Arrival, Batch, decode
from radar.pipeline import TOPIC, consume, process, publish
from radar.storage import roll

RAW = Path("tests/fixtures/sncf.pb").read_bytes()
TS = 1797619944


def test_recording_and_replay(tmp_path: Path) -> None:
    for _ in range(2):
        result = process(tmp_path, RAW, TS)
        assert result["arrivals"] == 47 and result["failed"] == 0
        assert result["skip_reasons"] == {"first_departure_only": 5}
    (file,) = tmp_path.rglob("*.parquet")
    assert pq.ParquetFile(file).read()["payload"][0].as_py() == RAW
    assert health(tmp_path)["feed_time"] == TS


def test_invalid(tmp_path: Path) -> None:
    sent = []
    result = process(tmp_path, b"broken", TS, sent.append)
    assert result["failed"] == 1 and health(tmp_path)["stale"]
    assert json.loads(sent[0])["sha256"] == result["sha256"]
    with pytest.raises(ValueError):
        decode(RAW, TS - 61)


def test_partial_feed() -> None:
    f = g.FeedMessage.FromString(RAW)
    f.entity.add().CopyFrom(f.entity[0])
    stop = f.entity[0].trip_update.stop_time_update[1]
    stop.stop_id = ""
    assert len(decode(f.SerializeToString(), TS).errors) == 2


def test_skip_reasons_are_exclusive() -> None:
    feed = g.FeedMessage.FromString(RAW)
    feed.entity[0].trip_update.trip.schedule_relationship = g.TripDescriptor.CANCELED
    stops = feed.entity[1].trip_update.stop_time_update
    stops[0].schedule_relationship = g.TripUpdate.StopTimeUpdate.SKIPPED
    stops[1].ClearField("arrival")
    batch = decode(feed.SerializeToString(), TS)
    assert batch.skip_reasons == {
        "first_departure_only": 3,
        "cancelled_trip": 1,
        "skipped_stop": 1,
        "missing_arrival_data": 1,
    }
    assert batch.skipped == 6


def test_windows(tmp_path: Path) -> None:
    def call(trip: str, age: int, delay: int) -> Arrival:
        return Arrival(
            day="20261218",
            trip=trip,
            station="S",
            sequence=1,
            eta=TS - age,
            delay=delay,
            line="L",
        )

    batch = Batch(
        TS,
        [
            call("1", 100, -60),
            call("2", 100, 300),
            call("3", 1800, 600),
            call("4", -1, 500),
        ],
        [],
        {},
    )
    for _ in range(2):
        windows = roll(tmp_path, batch)["windows"]
        assert len(windows) == 4
        for w in windows:
            if w["minutes"] == 30:
                assert (w["trains"], w["mean_seconds"], w["late_share"]) == (2, 120, 0)
            else:
                assert w["trains"] == 3 and w["late_share"] == pytest.approx(1 / 3)


def test_kafka_mock(tmp_path: Path) -> None:
    producer = Producer({"test.mock.num.brokers": 1})
    broker = next(iter(producer.list_topics(timeout=5).brokers.values()))
    consumer = Consumer(
        {
            "bootstrap.servers": f"{broker.host}:{broker.port}",
            "group.id": "sample",
            "auto.offset.reset": "earliest",
            "enable.auto.commit": False,
        }
    )
    publish(producer, TOPIC, RAW, TS)
    consume(tmp_path, consumer, producer, once=True)
    assert health(tmp_path)["arrivals"] == 47


def test_cache(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from radar import __main__ as app

    requests = []

    def fake(url: str) -> tuple[bytes, str]:
        requests.append(url)
        return RAW, ""

    monkeypatch.setattr(app, "ROOT", tmp_path)
    monkeypatch.setattr(app, "fetch", fake)
    app.poll()
    app.poll()
    assert requests == [app.LIVE]


def test_scheduled_poll_after_slow_download(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from radar import __main__ as app

    monkeypatch.setattr(app, "ROOT", tmp_path)
    assert app.initial_delay() == 0
    (tmp_path / "latest.pb").write_bytes(b"old")
    assert 0 < app.initial_delay() <= app.INTERVAL
    sent = []
    monkeypatch.setattr(app, "fetch", lambda url: (RAW, ""))
    monkeypatch.setattr(
        app, "publish", lambda producer, topic, body, ts: sent.append(body)
    )
    app.poll(Producer({"test.mock.num.brokers": 1}))
    assert sent == [RAW]


def test_retry() -> None:
    from http.server import BaseHTTPRequestHandler, HTTPServer
    from threading import Thread

    from radar import sources

    calls = []

    class Handler(BaseHTTPRequestHandler):
        def do_GET(self) -> None:
            calls.append(self.path)
            self.send_response(503 if len(calls) == 1 else 200)
            self.end_headers()
            self.wfile.write(RAW)

    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        Thread(target=server.serve_forever, daemon=True).start()
        try:
            assert sources.fetch(f"http://127.0.0.1:{server.server_port}/") == (RAW, "")
            assert len(calls) == 2
        finally:
            server.shutdown()
