"""The server. Start it with: uvicorn api.main:app --reload"""

from dataclasses import asdict
from datetime import datetime, timedelta, timezone

from fastapi import FastAPI

from collectors.base import Collector
from collectors.earthquakes import EarthquakeCollector
from core.confidence import assess
from core.grouping import group_reports

REFRESH_EVERY = timedelta(minutes=5)

app = FastAPI(title="proofmap")
collectors: list[Collector] = [EarthquakeCollector()]
last_attempt: dict[str, datetime] = {}


def refresh_if_due(now: datetime) -> None:
    for collector in collectors:
        previous = last_attempt.get(collector.name)
        if previous is None or now - previous >= REFRESH_EVERY:
            last_attempt[collector.name] = now
            collector.refresh()


@app.get("/events")
def events() -> dict:
    now = datetime.now(timezone.utc)
    refresh_if_due(now)
    reports = [report for collector in collectors for report in collector.reports]
    return {
        "events": [
            {"kind": event.kind, "last_seen": event.last_seen, **asdict(assess(event, now))}
            for event in group_reports(reports)
        ],
        "sources": [
            {"name": c.name, "status": c.status(now),
             "last_success": c.last_success, "last_error": c.last_error}
            for c in collectors
        ],
    }
