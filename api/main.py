"""The server. Start everything with: python run.py"""

import os
from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from threading import Event as Signal, Lock, Thread

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from collectors.base import Collector
from collectors.earthquakes import EarthquakeCollector
from collectors.fires import FireCollector
from collectors.news import NewsCollector
from collectors.rain import RainCollector
from collectors.region import EAST, NORTH, SOUTH, WEST
from core.confidence import assess
from core.explanations import missing_evidence, other_explanations
from core.grouping import group_reports
from core.models import Event, Report
from core.places import describe_point, km_between
from core.store import Store

ROOT = Path(__file__).parent.parent
RETRY_AFTER_FAILURE = timedelta(minutes=5)
SHOW_FOR = timedelta(days=2)
MAX_COPIES_SENT = 20

store = Store(os.environ.get("PROOFMAP_DB", ROOT / "data" / "proofmap.db"))
collectors: list[Collector] = [
    EarthquakeCollector(), FireCollector(), RainCollector(), NewsCollector(),
]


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


def other_heat_near(event: Event, reports: list[Report]) -> int:
    """How much unrelated heat was seen near this event at about that time."""
    if not {"news", "satellite"} <= event.types:
        return 0
    news = next(r for r in event.reports if r.source_type == "news")
    mine = {report.id for report in event.reports}
    return sum(
        report.source_type == "satellite"
        and report.id not in mine
        and abs(report.observed_at - news.observed_at) <= timedelta(hours=24)
        and km_between(report.latitude, report.longitude, news.latitude, news.longitude) <= 50
        for report in reports
    )


def describe(event: Event, reports: list[Report], collected: set[str], now: datetime) -> dict:
    assessment = assess(event, now, other_heat_near(event, reports))
    # Not the first report of all, which may be heat that we set aside.
    first = assessment.independent_reports[0]
    details = asdict(assessment)
    details["copy_count"] = len(assessment.copies)
    details["copies"] = details["copies"][:MAX_COPIES_SENT]
    return {
        "id": event.reports[0].id,
        "kind": event.kind,
        "place": describe_point(first.latitude, first.longitude),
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
            reports = store.since(now - SHOW_FOR)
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


# The finished map, if it has been built. This must come after the addresses above.
if (ROOT / "web" / "dist").is_dir():
    app.mount("/", StaticFiles(directory=ROOT / "web" / "dist", html=True))
