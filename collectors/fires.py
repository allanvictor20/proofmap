"""Strong heat seen by a satellite, from NASA's fire service. No key needed.

The satellite sees heat, not fire. A detection can be a burning building, a
farmer clearing a field, a volcano or a factory.
"""

import csv
import io
from datetime import datetime, timedelta, timezone
from math import floor

import httpx

from collectors.base import Collector
from collectors.region import in_east_africa
from core.models import Report

URL = (
    "https://firms.modaps.eosdis.nasa.gov/data/active_fire/"
    "suomi-npp-viirs-c2/csv/SUOMI_VIIRS_C2_Global_24h.csv"
)
NEEDED_COLUMNS = {"latitude", "longitude", "acq_date", "acq_time", "confidence", "frp"}

# One fire often fills several neighbouring detections. Those seen in the same
# pass and the same square become one report. 0.05 degrees is about 5.5 km.
SQUARE_DEGREES = 0.05


def _observed_at(row: dict) -> datetime:
    """The file gives a date, and a time such as "0005" for five past midnight."""
    time = row["acq_time"].replace(":", "").zfill(4)
    seen = datetime.strptime(f"{row['acq_date']} {time}", "%Y-%m-%d %H%M")
    return seen.replace(tzinfo=timezone.utc)


def parse(text: str) -> list[Report]:
    rows = csv.DictReader(io.StringIO(text))
    missing = NEEDED_COLUMNS - set(rows.fieldnames or [])
    if missing:
        # An error page must count as a failure, not as "no fires today".
        raise ValueError(f"not a fire file; missing columns: {sorted(missing)}")

    squares: dict[tuple, list[tuple[float, float, float]]] = {}
    for row in rows:
        try:
            latitude, longitude = float(row["latitude"]), float(row["longitude"])
            power = float(row["frp"])
            seen = _observed_at(row)
        except (AttributeError, TypeError, ValueError):
            continue  # skip one damaged row, keep the rest
        if not in_east_africa(latitude, longitude):
            continue
        if (row["confidence"] or "").strip().lower() in {"l", "low"}:
            continue
        # floor, not int: int rounds towards zero, which would join the
        # squares on either side of the equator.
        square = (seen, floor(latitude / SQUARE_DEGREES), floor(longitude / SQUARE_DEGREES))
        squares.setdefault(square, []).append((power, latitude, longitude))

    reports = []
    for (seen, row_number, column_number), detections in squares.items():
        power, latitude, longitude = max(detections)  # the strongest heat
        count = len(detections)
        reports.append(Report(
            id=f"nasa-viirs:{seen:%Y%m%dT%H%M}:{row_number}:{column_number}",
            source="nasa-viirs",
            source_type="satellite",
            kind="fire",
            title=f"Strong heat seen from space ({count} detection{'s' if count > 1 else ''}, "
                  f"up to {power:g} megawatts)",
            latitude=latitude,
            longitude=longitude,
            observed_at=seen,
            url="https://firms.modaps.eosdis.nasa.gov/map/",
        ))
    return reports


class FireCollector(Collector):
    name = "fires"
    source_type = "satellite"
    refresh_every = timedelta(minutes=30)  # the file is large and changes slowly
    stale_after = timedelta(hours=2)

    def fetch(self) -> list[Report]:
        response = httpx.get(URL, timeout=60)
        response.raise_for_status()
        return parse(response.text)
