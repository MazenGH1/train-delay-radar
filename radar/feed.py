"""Decode one full feed. Preserve early arrivals and distinguish absent delays from zero."""

from collections import Counter
from datetime import datetime
from typing import NamedTuple

from google.transit import gtfs_realtime_pb2 as gtfs
from pydantic import BaseModel, Field


class Arrival(BaseModel):
    day: str
    trip: str = Field(min_length=1, max_length=512)
    station: str = Field(min_length=1, max_length=256)
    sequence: int
    eta: int
    delay: int = Field(ge=-86400, le=86400)
    line: str


class Batch(NamedTuple):
    timestamp: int
    rows: list[Arrival]
    errors: list[dict]
    skip_reasons: dict[str, int]

    @property
    def skipped(self) -> int:
        return sum(self.skip_reasons.values())


def decode(raw: bytes, received: int) -> Batch:
    feed = gtfs.FeedMessage.FromString(raw)
    ts = feed.header.timestamp
    if (
        not feed.header.gtfs_realtime_version
        or feed.header.incrementality
        or not 1_500_000_000 < ts <= received + 60
    ):
        raise ValueError("Invalid snapshot header or future timestamp")
    rows, errors, seen = [], [], set()
    skips: Counter[str] = Counter()
    for index, entity in enumerate(feed.entity):
        update = entity.trip_update
        trip = update.trip
        try:
            if not entity.id or not trip.trip_id or entity.id in seen:
                raise ValueError("Missing or repeated entity or missing trip")
            seen.add(entity.id)
            datetime.strptime(trip.start_date, "%Y%m%d")
            if trip.schedule_relationship == gtfs.TripDescriptor.CANCELED:
                skips["cancelled_trip"] += 1
                continue
            # SNCF embeds the route in trip_id when route_id is absent.
            line = trip.route_id or (
                ("FR:Line::" + trip.trip_id.split("FR:Line::", 1)[1].split(":", 1)[0])
                if "FR:Line::" in trip.trip_id
                else "unknown"
            )
            for pos, stop in enumerate(update.stop_time_update):
                a = stop.arrival
                if stop.schedule_relationship:
                    skips[
                        "skipped_stop"
                        if stop.schedule_relationship == 1
                        else "other_relationship"
                    ] += 1
                    continue
                if not (a.HasField("delay") and a.HasField("time")):
                    if (
                        not pos
                        and stop.HasField("departure")
                        and not stop.HasField("arrival")
                    ):
                        skips["first_departure_only"] += 1
                    else:
                        skips["missing_arrival_data"] += 1
                    continue
                try:
                    if abs(a.time - ts) > 172800:
                        raise ValueError("Arrival outside two-day safety bound")
                    rows.append(
                        Arrival(
                            day=trip.start_date,
                            trip=trip.trip_id,
                            station=stop.stop_id,
                            sequence=stop.stop_sequence or pos + 1,
                            eta=a.time,
                            delay=a.delay,
                            line=line,
                        )
                    )
                except ValueError as exc:
                    errors.append(
                        {"entity": index, "stop": pos, "reason": str(exc)[:300]}
                    )
        except ValueError as exc:
            errors.append({"entity": index, "reason": str(exc)[:300]})
    return Batch(ts, rows, errors, dict(skips))
