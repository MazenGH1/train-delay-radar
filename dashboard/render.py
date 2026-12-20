"""Render escaped labels. The only script is the bundled map controller."""

import re
from datetime import UTC, datetime
from html import escape
from pathlib import Path

from metrics import PARIS
from risk import panel

HERE = Path(__file__).parent
REGIONS = (HERE / "regions.txt").read_text().strip()
CITIES = [
    ("Paris", 2.35, 48.85),
    ("Lille", 3.06, 50.63),
    ("Strasbourg", 7.75, 48.58),
    ("Nantes", -1.55, 47.22),
    ("Lyon", 4.84, 45.76),
    ("Bordeaux", -0.58, 44.84),
    ("Toulouse", 1.44, 43.6),
    ("Marseille", 5.37, 43.29),
    ("Rennes", -1.68, 48.11),
    ("Dijon", 5.04, 47.32),
]
ICONS = [
    "M5 15V6Q5 3 12 3T19 6V15Q19 18 16 18H8Q5 18 5 15ZM5 11H19M9 18L6 21M15 18L18 21M9 14V15M15 14V15",
    "M21 12A9 9 0 1 1 3 12A9 9 0 1 1 21 12M12 6V12L16 14",
    "M12 3L22 20H2ZM12 9V13M12 16V17",
    "M12 22Q4 14 4 10A8 8 0 1 1 20 10Q20 14 12 22ZM15 10A3 3 0 1 1 9 10A3 3 0 1 1 15 10",
]


def color(delay: float) -> str:
    return "#d84842" if delay > 15 else "#ed9c16" if delay > 5 else "#008b7b"


def station_map(rows: list) -> str:
    points = []
    for name, x, y, delay, n in rows:
        tip = escape(f"{name} · {delay:+.1f} min · {n} {'stop' if n == 1 else 'stops'}")
        points.append(
            f'<circle cx="{(x + 6) * 40:.1f}" cy="{(51.9 - y) * 58:.1f}" r="{4 if delay > 5 else 3.1}" fill="{color(delay)}" data-info="{tip}"/>'
        )
    labels = "".join(
        f'<text x="{(x + 6) * 40}" y="{(51.9 - y) * 58 - 7}" text-anchor="middle">{city}</text>'
        for city, x, y in CITIES
    )
    return f"""<div class="map"><svg viewBox="0 0 620 580" aria-label="Station delays in mainland France">
    <path d="{REGIONS}" fill="#fdfefe" stroke="#bfd0dc" stroke-width="1.5"/>
    <g stroke="white" stroke-width=".7" opacity=".9">{"".join(points)}</g>{labels}</svg>
    <div class="tools"><button aria-label="Zoom in">+</button><button aria-label="Zoom out">−</button><button aria-label="Reset map">↺</button></div>
    <div class="tip">{"Select a station for details" if rows else "No recent station estimates"}</div></div>"""


def ranking(lines: list) -> str:
    peak = max([abs(v) for _, v, _ in lines] + [1])
    html = ""
    for i, (name, delay, n) in enumerate(lines, 1):
        html += f"""<div class="row"><span class="index">{i:02}</span><div style="min-width:0">
        <span class="name" title="{escape(name)} · {n} {"stop" if n == 1 else "stops"}">{escape(name)}</span>
        <div class="track"><div class="bar" style="background:{color(delay)};width:{abs(delay) / peak * 100:.2f}%"></div></div>
        </div><span class="right">{delay:.1f} min</span></div>"""
    return html or "Waiting for lines with five stops today."


def hourly(rows: list) -> str:
    vals = {h: (d, n) for h, d, n in rows}
    peak = max([abs(d) for _, d, _ in rows] + [1])
    bars = ""
    for h in range(24):
        d, n = vals.get(h, (0, 0))
        tip = (
            f"{h:02}:00 · {d:.1f} min · {n} {'stop' if n == 1 else 'stops'}"
            if n
            else f"{h:02}:00 · No data"
        )
        bar = (
            f'<i style="height:{abs(d) / peak * 78:.1f}%;background:{color(d) if d >= 0 else "#557fae"}"></i>'
            if n
            else ""
        )
        bars += f'<div class="hour" tabindex="0" aria-label="{tip}">{bar}<small>{h:02}</small></div>'
    if not rows:
        return '<span class="muted">No scheduled stops recorded today.</span>'
    return (
        f'<div class="axis"><span>{peak:.1f}</span><span>{peak / 2:.1f}</span><span>0</span></div>'
        + bars
    )


def page(
    data: dict, state: dict, label: str, now: datetime, *, static: bool = False
) -> str:
    trains, avg, late, stations = data["kpi"]
    cards = ""
    values = [
        ("Trains tracked", f"{trains:,}", "", "Distinct services"),
        ("Average delay", f"{avg:.1f}" if avg is not None else "—", "min", "Per stop"),
        (
            "Over 5 min late",
            f"{late:.1f}" if late is not None else "—",
            "%",
            "Share of stops",
        ),
        ("Stations", f"{stations:,}", "", "With estimates"),
    ]
    for path, (name, value, unit, note) in zip(ICONS, values, strict=True):
        cards += f"""<div class="card kpi"><span class="icon"><svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="{path}"/></svg></span>
        <div class="kname">{name}</div><div class="value">{value}<span>{unit}</span></div><small>{note}</small></div>"""
    stamp = data["stamp"]
    received = (
        datetime.fromtimestamp(state["received"], PARIS).strftime("%H:%M:%S")
        if state.get("received")
        else "—"
    )
    badge = f'<span class="badge {"" if label == "Live" else "warn"}"><span class="dot"></span>{label}</span>'
    banner = ""
    period = "Today"
    source_label = "Live estimates"
    freshness = "Charts refresh after each warehouse build (about 10 min). Health checked every minute."
    risk = panel(
        data["future"],
        now,
        label,
        Path("demo/model.json") if static else Path("data/models/current.json"),
    )
    if static:
        period = "Today · sample"
        source_label = "Snapshot estimates"
        badge = '<span class="badge">Snapshot</span>'
        banner = f"""<div class="snapshot"><b>Periodic snapshot · Generated {now:%d %b %Y, %H:%M %Z} ({now.astimezone(UTC):%H:%M UTC})</b><br>
        Scheduled every six hours. One SNCF feed sample, not continuous coverage.
        Next-hour estimates refer to the hour after generation.</div>"""
        freshness = '<a download href="snapshot.json">Download snapshot data (ODbL 1.0)</a> · <a href="https://github.com/MazenGH1/train-delay-radar">Source and methods</a>'
    health = "".join(
        f"<div><small>{k}</small><b>{v}</b></div>"
        for k, v in [
            ("Last ingestion", received),
            ("Chart snapshot", stamp.strftime("%H:%M:%S")),
            (
                "Arrival events",
                f"{state['arrivals']:,}" if "arrivals" in state else "—",
            ),
            ("Failed records", int(state["failed"]) if "failed" in state else "—"),
        ]
    )
    legend = "".join(
        f'<span><i class="dot" style="color:{color(v)}"></i>{t}</span>'
        for v, t in [(0, "≤ 5 min"), (6, "5–15 min"), (16, "> 15 min")]
    )
    markup = f"""<style>{(HERE / "style.css").read_text()}</style>
    <div id="radar"><div class="head"><div class="brand">
    <svg class="logo" viewBox="0 0 32 32" stroke="currentColor" fill="none" stroke-width="2"><circle cx="16" cy="16" r="13"/><circle cx="16" cy="16" r="7" opacity=".6"/><path d="M16 16L26 6"/><circle cx="16" cy="16" r="2" fill="currentColor"/><circle cx="8" cy="20" r="2" fill="currentColor"/></svg>
    Train Delay Radar <span class="country">FRANCE</span></div>
    <div class="flex"><span class="clock muted">{now:%d %b %Y} · Paris time</span>{badge}</div></div>
    {banner}<div class="notice"><span><b>{source_label}</b> · SNCF forecasts are separate from observed arrivals. Cards and map cover the hour ending {stamp:%d %b, %H:%M} Paris time.</span></div>
    <div class="grid kpis">{cards}</div>
    <div class="grid"><div class="card"><div class="title">Station map <span class="tag">Last 60 min</span></div>
    <div class="muted">Average delay by station · Mainland France and nearby stops</div>
    {station_map(data["stations"])}<div class="legend">{legend}</div></div>
    <div class="card"><div class="title">Most delayed lines <span class="tag">{period}</span></div>
    <div class="muted">Top 10 by average delay · Minimum 5 stops per line</div>
    <div class="rank">{ranking(data["lines"])}</div></div></div>
    <div class="grid"><div class="card"><div class="title">Delay by hour <span class="tag">{period}</span></div>
    <div class="muted">Mean delay in minutes · Blue shows minutes early</div>
    <div class="hourly">{hourly(data["hours"])}</div></div>
    <div class="card"><div class="title">Pipeline health {badge}</div><div class="muted">Latest ingestion batch · Paris time</div>
    <div class="health">{health}</div></div></div>
    {risk}
    <footer>{freshness} Signed delays include early arrivals.<br>
    <a href="https://transport.data.gouv.fr/datasets/horaires-sncf">SNCF Voyageurs</a> · Retards des trains : <a href="https://trainnomade.fr/donnees/retards-trains/">Train Nomade</a>, d'après le temps réel SNCF Voyageurs · Rail data under <a href="https://opendatacommons.org/licenses/odbl/1-0/">ODbL 1.0</a> · <a href="https://github.com/MazenGH1/train-delay-radar/blob/main/DATA_LICENSE.md">Data notices</a> · Boundaries © IGN 2018 via <a href="https://github.com/gregoiredavid/france-geojson">France GeoJSON</a> · Licence Ouverte</footer></div>
    <script>{(HERE / "map.js").read_text()}</script>"""
    # Streamlit strips inline SVG tags. Pass drawings as escaped XML to the
    # local renderer. Feed text is already escaped inside the XML attributes.
    return re.sub(
        r"<svg .*?</svg>",
        lambda match: (
            '<span data-drawing="'
            + escape(
                match[0].replace("<svg ", '<svg xmlns="http://www.w3.org/2000/svg" ')
            )
            + '"></span>'
        ),
        markup,
        flags=re.DOTALL,
    )
