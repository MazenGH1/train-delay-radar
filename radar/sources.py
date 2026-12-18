"""One cached fetch per feed interval. All URLs are fixed by the application."""

import csv
import io
import time
import zipfile
from datetime import date
from pathlib import Path

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .storage import archive, atomic

LIVE = "https://proxy.transport.data.gouv.fr/resource/sncf-gtfs-rt-trip-updates"
STATIC = "https://eu.ftp.opendatasoft.com/sncf/plandata/Export_OpenData_SNCF_GTFS_NewTripId.zip"
HISTORY = "https://api.trainnomade.fr/donnees/v1/retards/"


def fetch(url: str, etag: str = "") -> tuple[bytes, str] | None:
    with requests.Session() as session:
        retry = Retry(
            total=3,
            backoff_factor=1,
            backoff_jitter=0.5,
            status_forcelist=(429, 500, 502, 503, 504),
        )
        session.mount(url, HTTPAdapter(max_retries=retry))
        headers = {"If-None-Match": etag} if etag else {}
        with session.get(
            url, timeout=(5, 30), headers=headers, stream=True, allow_redirects=False
        ) as response:
            if response.status_code == 304:
                return None
            if response.status_code != 200:
                raise ValueError(f"Unexpected HTTP status {response.status_code}")
            body = bytearray()
            for chunk in response.iter_content(65536):
                body.extend(chunk)
                if len(body) > (12 if url == LIVE else 128) * 1024**2:
                    raise ValueError("Download too large")
            return bytes(body), response.headers.get("ETag", "")


def reference(root: Path, day: date | None = None) -> None:
    if day:
        if day >= date.today():
            raise ValueError("Choose a completed service day")
        if any((root / "raw" / "history" / f"date={day}").glob("*.parquet")):
            return
        response = fetch(f"{HISTORY}{day}.csv")
        if not response:
            return
        body, _ = response
        reader = csv.DictReader(
            io.TextIOWrapper(io.BytesIO(body), encoding="utf-8-sig")
        )
        if not {
            "date",
            "train",
            "gare_uic",
            "retard_arrivee_s",
            "passage_constate",
        } <= set(reader.fieldnames or []):
            raise ValueError("Unknown archive format")
        count = 0
        for row in reader:
            if row["date"] != day.isoformat() or None in row:
                raise ValueError("Invalid archive row")
            count += 1
        if not count:
            raise ValueError("Empty file")
        archive(root, "history", body, int(time.time()), day.isoformat())
    else:
        tag = root / "static.etag"
        response = fetch(STATIC, tag.read_text() if tag.exists() else "")
        if response:
            body, etag = response
            with zipfile.ZipFile(io.BytesIO(body)) as z:
                if (
                    not {"trips.txt", "stop_times.txt", "stops.txt", "routes.txt"}
                    <= set(z.namelist())
                    or sum(i.file_size for i in z.infolist()) > 1024**3
                    or z.testzip()
                ):
                    raise ValueError("Invalid GTFS archive")
            archive(root, "static", body, int(time.time()))
            atomic(tag, etag.encode())
