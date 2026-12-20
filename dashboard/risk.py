"""Display schedule-only risk for the next hour of known live services."""

import json
from datetime import datetime
from html import escape
from pathlib import Path

from metrics import PARIS

from ml.score import probability


def upcoming(rows: list, model: dict, now: float) -> list:
    scored = []
    for scheduled, station, name, line in rows:
        if now < scheduled <= now + 3600:
            when = datetime.fromtimestamp(scheduled, PARIS)
            p = probability(model, station, when.hour, when.isoweekday())
            scored.append((p, when.strftime("%H:%M"), name, line))
    return sorted(scored, key=lambda r: (-r[0], r[1], r[2], r[3]))


def panel(
    rows: list,
    now: datetime,
    status: str,
    path: Path = Path("data/models/current.json"),
) -> str:
    if not path.exists():
        return '<div class="card">Next-hour predictions unavailable. Run make train to evaluate and publish a model.</div>'
    model = json.loads(path.read_text())
    scores = upcoming(rows, model, now.timestamp()) if status == "Live" else []
    message = (
        "No upcoming arrivals in the latest snapshot."
        if status == "Live"
        else "Estimates paused until fresh data arrives."
    )
    items = ""
    for risk, time, name, line in scores[:5]:
        items += f'<div class="prediction"><span>{time}</span><div><b>{escape(name)}</b><br><small>{escape(line)}</small></div><strong>{risk:.1%}</strong></div>'
    chart = ""
    values = model["importance"]
    for key, label in (
        ("station", "Station"),
        ("hour", "Scheduled hour"),
        ("weekday", "Weekday"),
    ):
        v = float(values[key])
        width = 100 * v / max(max(values.values()), 0.001)
        chart += f'<div class="factor">{label} <b>{v:.3f}</b><div class="track"><div class="bar" style="width:{width:.2f}%;background:#008575"></div></div></div>'
    return f"""<div class="grid"><div class="card"><div class="title">Next hour · Risk estimates <span class="tag">Exploratory estimate</span></div>
    <div class="muted">Chance of arriving more than 5 min late · Highest of {len(scores):,} upcoming stops · Paris time</div>
    {items or message}
    <small>Based on past patterns. Current disruptions are excluded.</small></div>
    <div class="card"><div class="title">Feature importance</div>
    <div class="muted">Typical contribution to the model score, in log-odds</div>
    {chart}
    <small>Longer bars mean more influence across training stops. They do not establish cause.</small>
    <div class="muted">Version {escape(model["version"])}</div></div></div>"""
