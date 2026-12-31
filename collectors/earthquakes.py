"""Earthquakes from the United States Geological Survey. No key needed."""

from datetime import datetime, timezone

from collectors.base import Collector, download
from collectors.region import in_east_africa
from core.models import Report

URL = "https://earthquake.usgs.gov/earthquakes/feed/v1.0/summary/2.5_day.geojson"


def parse(data: dict) -> list[Report]:
    if not data["features"]:
        # The world has several earthquakes of this size every day.
        raise ValueError("the list has no earthquakes anywhere in the world")
    reports = []
    for feature in data["features"]:
        longitude, latitude = feature["geometry"]["coordinates"][:2]
        details = feature["properties"]
        if not in_east_africa(latitude, longitude) or details.get("status") == "deleted":
            continue
        reports.append(Report(
            id=f"usgs:{feature['id']}",
            source="US Geological Survey",
            source_type="sensor",
            kind="earthquake",
            title=details["title"],
            latitude=latitude,
            longitude=longitude,
            observed_at=datetime.fromtimestamp(details["time"] / 1000, timezone.utc),
            url=details.get("url") or "",
            trust="reviewed" if details.get("status") == "reviewed" else "measured",
        ))
    return reports


class EarthquakeCollector(Collector):
    name = "earthquakes"
    source_type = "sensor"

    def fetch(self) -> list[Report]:
        data = download(URL).json()
        reports = parse(data)
        self.looked_at = f"{len(data['features'])} earthquakes worldwide in the last day"
        return reports
