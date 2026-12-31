"""The server. Start everything with: python run.py"""

import os
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from math import floor
from pathlib import Path
from threading import Event as Signal, Lock, Thread

from fastapi import FastAPI, HTTPException
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles

from collectors.base import Collector
from collectors.earthquakes import EarthquakeCollector
from collectors.fires import FireCollector
from collectors.health import HealthCollector
from collectors.news import NewsCollector
from collectors.region import EAST, NORTH, SOUTH, WEST
from collectors.weather import WeatherCollector
from core.confidence import assess
from core.explanations import missing_evidence, other_explanations
from core.grouping import group_reports
from core.models import Event, Report
from core.places import describe_point, km_between
from core.store import Store
from layers.base import SavedLayer
from layers.catalogue import build_layers
from layers.lookup import look_up

ROOT = Path(__file__).parent.parent
RETRY_AFTER_FAILURE = timedelta(minutes=5)
SHOW_FOR = timedelta(days=2)
SHOW_OUTBREAKS_FOR = timedelta(days=45)
MAX_COPIES_SENT = 20

store = Store(os.environ.get("PROOFMAP_DB", ROOT / "data" / "proofmap.db"))
collectors: list[Collector] = [
    EarthquakeCollector(), FireCollector(), WeatherCollector(), HealthCollector(), NewsCollector(),
]

layers = build_layers()


def keep_refreshing(collector: Collector, stop: Signal) -> None:
    """Runs in the background, so a slow source never holds up the page."""
    collector.last_success = store.last_success(collector.name)
    while not stop.is_set():
        collector.refresh(store)
        wait = collector.refresh_every
        if collector.last_error:
            wait = min(wait, RETRY_AFTER_FAILURE)
        stop.wait(wait.total_seconds())


@asynccontextmanager
async def lifespan(app: FastAPI):
    stop = Signal()
    for collector in collectors:
        Thread(target=keep_refreshing, args=(collector, stop), daemon=True).start()
    yield
    stop.set()


app = FastAPI(title="proofmap", lifespan=lifespan)
app.add_middleware(GZipMiddleware, minimum_size=1000)  # saves mobile data


def other_heat_near(event: Event, reports: list[Report]) -> int:
    """How many other hot spots were seen near this event at about that time.

    Two satellites, or two passes, that see one spot must count it once. So this
    counts squares of about 2 km, not detections.
    """
    if event.kind != "fire" or not {"news", "satellite"} <= event.types:
        return 0
    news = next(r for r in event.reports if r.source_type == "news")

    def square(report: Report) -> tuple[int, int]:
        return floor(report.latitude / 0.02), floor(report.longitude / 0.02)

    mine = {square(r) for r in event.reports if r.source_type == "satellite"}
    others = {
        square(report)
        for report in reports
        if report.source_type == "satellite"
        and report.kind == "fire"
        and abs(report.observed_at - news.observed_at) <= timedelta(hours=24)
        and km_between(report.latitude, report.longitude, news.latitude, news.longitude) <= 50
    }
    return len(others - mine)


def describe(event: Event, reports: list[Report], collected: set[str], now: datetime) -> dict:
    assessment = assess(event, now, other_heat_near(event, reports))
    # Not simply the first report, which may be heat we set aside, or only a clue.
    first = next(r for r in assessment.independent_reports if r.kind == event.kind)
    if event.kind == "outbreak":
        place = first.country
    else:
        place = describe_point(first.latitude, first.longitude)
    details = asdict(assessment)
    details["copy_count"] = len(assessment.copies)
    details["copies"] = details["copies"][:MAX_COPIES_SENT]
    return {
        "id": event.reports[0].id,
        "kind": event.kind,
        "topic": first.topic,
        "place": place,
        "is_over": event.is_over,
        "latitude": first.latitude,
        "longitude": first.longitude,
        "last_seen": event.last_seen,
        **details,
        "other_explanations": other_explanations(event, assessment),
        "missing": missing_evidence(event, collected),
    }


_cache: dict = {"key": None, "events": []}
_cache_lock = Lock()


def current_events(now: datetime) -> list[dict]:
    """Work the events out again only when something may have changed."""
    key = (store.version, now.replace(second=0, microsecond=0))
    with _cache_lock:
        if _cache["key"] != key:
            reports = store.since(now - SHOW_FOR, outbreaks_since=now - SHOW_OUTBREAKS_FOR)
            collected = {collector.source_type for collector in collectors}
            _cache["events"] = [
                describe(event, reports, collected, now) for event in group_reports(reports)
            ]
            _cache["key"] = key
        return _cache["events"]


@app.get("/api/events")
def events() -> dict:
    now = datetime.now(timezone.utc)
    return {
        "region": {"south": SOUTH, "north": NORTH, "west": WEST, "east": EAST},
        "events": current_events(now),
        "sources": [
            {"name": c.name, "status": c.status(now), "last_success": c.last_success,
             "last_error": c.last_error, "looked_at": c.looked_at, "note": c.note}
            for c in collectors
        ],
    }


@app.get("/api/layers")
def list_layers() -> list[dict]:
    """What there is to show. This downloads nothing."""
    return [layer.describe() for layer in layers.values()]


@app.get("/api/layers/{name}")
def show_layer(name: str) -> dict:
    """The items in one layer. Asking for it is what makes it download."""
    if name not in layers:
        raise HTTPException(404, "There is no such layer")
    layer = layers[name]
    layer.refresh_if_due()
    return {**layer.describe(), "items": layer.current()}


@app.get("/api/near")
def near(latitude: float, longitude: float, km: float = 50) -> list[dict]:
    """What stands near a point, nearest first: power stations, bases, ports and so on."""
    found = []
    for layer in layers.values():
        if not isinstance(layer, SavedLayer) and layer.name != "airports":
            continue
        for item in layer.current():
            if "path" in item:
                continue  # a cable or pipeline is a line, and its marker is not where it is
            away = km_between(latitude, longitude, item["latitude"], item["longitude"])
            if away <= min(km, 200):
                found.append({"layer": layer.name, "layer_title": layer.title, "id": item["id"],
                              "name": item["name"], "km": round(away)})
    return sorted(found, key=lambda place: place["km"])[:12]


@app.get("/api/lookup")
def lookup(q: str) -> dict:
    try:
        return look_up(q[:200])
    except ValueError as error:
        raise HTTPException(400, str(error)) from error
    except Exception as error:
        raise HTTPException(502, "The registry did not answer. Try again in a minute.") from error


# The finished map, if it has been built. This must come after the addresses above.
if (ROOT / "web" / "dist").is_dir():
    app.mount("/", StaticFiles(directory=ROOT / "web" / "dist", html=True))
