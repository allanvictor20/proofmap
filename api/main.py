"""The server. Start it with: uvicorn api.main:app --reload"""

from contextlib import asynccontextmanager
from dataclasses import asdict
from datetime import datetime, timedelta, timezone
from threading import Event as Signal, Thread

from fastapi import FastAPI

from collectors.base import Collector
from collectors.earthquakes import EarthquakeCollector
from collectors.fires import FireCollector
from collectors.region import EAST, NORTH, SOUTH, WEST
from core.confidence import assess
from core.explanations import missing_evidence, other_explanations
from core.grouping import group_reports

RETRY_AFTER_FAILURE = timedelta(minutes=5)

collectors: list[Collector] = [EarthquakeCollector(), FireCollector()]


def keep_refreshing(collector: Collector, stop: Signal) -> None:
    """Runs in the background, so a slow source never holds up the page."""
    while not stop.is_set():
        collector.refresh()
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


@app.get("/events")
def events() -> dict:
    now = datetime.now(timezone.utc)
    reports = [report for collector in collectors for report in collector.reports]
    collected = {collector.source_type for collector in collectors}
    return {
        "region": {"south": SOUTH, "north": NORTH, "west": WEST, "east": EAST},
        "events": [
            {
                "id": event.reports[0].id,
                "kind": event.kind,
                "latitude": event.reports[0].latitude,
                "longitude": event.reports[0].longitude,
                "last_seen": event.last_seen,
                **asdict(assess(event, now)),
                "other_explanations": other_explanations(event),
                "missing": missing_evidence(event, collected),
            }
            for event in group_reports(reports)
        ],
        "sources": [
            {"name": c.name, "status": c.status(now),
             "last_success": c.last_success, "last_error": c.last_error}
            for c in collectors
        ],
    }
