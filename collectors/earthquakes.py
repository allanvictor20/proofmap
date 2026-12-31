"""Earthquakes from the United States Geological Survey. No key needed."""

from datetime import datetime, timezone

import httpx

from collectors.base import Collector
from core.models import Report

URL = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson"

# A rough box around East Africa: south, north, west, east.
SOUTH, NORTH, WEST, EAST = -12.0, 15.0, 28.0, 52.0


def parse(data: dict) -> list[Report]:
    reports = []
    for feature in data["features"]:
        longitude, latitude = feature["geometry"]["coordinates"][:2]
        if not (SOUTH <= latitude <= NORTH and WEST <= longitude <= EAST):
            continue
        details = feature["properties"]
        reports.append(Report(
            id=f"usgs:{feature['id']}",
            source="usgs",
            source_type="sensor",
            kind="earthquake",
            title=details["title"],
            latitude=latitude,
            longitude=longitude,
            observed_at=datetime.fromtimestamp(details["time"] / 1000, timezone.utc),
            url=details.get("url") or "",
        ))
    return reports


class EarthquakeCollector(Collector):
    name = "earthquakes"

    def fetch(self) -> list[Report]:
        response = httpx.get(URL, timeout=15)
        response.raise_for_status()
        return parse(response.json())
