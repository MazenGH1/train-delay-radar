import json
import os
from datetime import datetime
from pathlib import Path

import duckdb
import streamlit as st
from metrics import PARIS, metrics, status
from render import page

st.set_page_config(
    page_title="Train Delay Radar · France", page_icon="🚆", layout="wide"
)
DATA = Path("data")
DB = DATA / "radar.duckdb"


@st.cache_data(max_entries=3, show_spinner=False)
def snapshot(version: int, day: str) -> dict:
    return metrics(DB, day)


@st.fragment(run_every=60)
def refresh() -> None:
    now = datetime.now(PARIS)
    try:
        results = snapshot(DB.stat().st_mtime_ns, now.date().isoformat())
    except (OSError, duckdb.Error):
        st.warning(
            "Waiting for DuckDB. Check warehouse logs if this persists. Retrying in one minute."
        )
        return
    if not results:
        st.info("Waiting for the first train estimates.")
        return
    try:
        state = json.loads((DATA / "health.json").read_bytes())
    except (OSError, ValueError):
        state = {}
    label = status(
        state, results["stamp"], now.timestamp(), int(os.getenv("POLL_SECONDS", "120"))
    )
    st.html(page(results, state, label, now), unsafe_allow_javascript=True)


refresh()
