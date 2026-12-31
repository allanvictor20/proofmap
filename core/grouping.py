"""Decide which reports may describe the same event."""

from datetime import timedelta
from math import asin, cos, degrees, floor, radians, sin, sqrt

from core.models import Event, Report

# Starting guesses. Change them once there are real examples to check against.
MAX_DISTANCE_KM = 25
MAX_TIME_APART = timedelta(hours=24)
EARTH_RADIUS_KM = 6371


def distance_km(a: Report, b: Report) -> float:
    """Distance along the Earth's surface (the haversine formula)."""
    lat_a, lat_b = radians(a.latitude), radians(b.latitude)
    half_lat = (lat_b - lat_a) / 2
    half_lon = radians(b.longitude - a.longitude) / 2
    h = sin(half_lat) ** 2 + cos(lat_a) * cos(lat_b) * sin(half_lon) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(min(1.0, h)))


def may_match(a: Report, b: Report) -> bool:
    return (
        a.kind == b.kind
        and abs(a.observed_at - b.observed_at) <= MAX_TIME_APART
        and distance_km(a, b) <= MAX_DISTANCE_KM
    )


def group_reports(reports: list[Report]) -> list[Event]:
    """Put each report in the first event whose earliest report it matches.

    Comparing with the earliest report only stops an event from slowly
    spreading across the map, one nearby report at a time.

    To stay fast, events are filed in bands of latitude as tall as the
    distance limit. A match can only be in the same band or the ones beside it.
    """
    events: list[Event] = []
    bands: dict[int, list[int]] = {}  # band -> positions in the events list
    band_height = degrees(MAX_DISTANCE_KM / EARTH_RADIUS_KM)

    for report in sorted(reports, key=lambda r: (r.observed_at, r.id)):
        band = floor(report.latitude / band_height)
        nearby = sorted(
            position
            for number in (band - 1, band, band + 1)
            for position in bands.get(number, [])
        )
        for position in nearby:
            if may_match(events[position].reports[0], report):
                events[position].reports.append(report)
                break
        else:
            bands.setdefault(band, []).append(len(events))
            events.append(Event(kind=report.kind, reports=[report]))
    return events
