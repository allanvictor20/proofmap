"""Decide which reports may describe the same event."""

from datetime import timedelta
from math import degrees, floor

from core.models import Event, Report
from core.places import EARTH_RADIUS_KM, km_between

# Starting guesses. Change them once there are real examples to check against.
MAX_TIME_APART = timedelta(hours=24)
MAX_DISTANCE_KM = 25
# Satellites are precise and heat is common, so matches with them must be closer.
CLOSER_LIMITS = {
    frozenset({"satellite"}): 5,
    frozenset({"satellite", "news"}): 10,
}


def distance_km(a: Report, b: Report) -> float:
    return km_between(a.latitude, a.longitude, b.latitude, b.longitude)


def match_distance(a: Report, b: Report) -> float | None:
    """How far apart two matching reports are, or None if they do not match."""
    if a.kind != b.kind or abs(a.observed_at - b.observed_at) > MAX_TIME_APART:
        return None
    limit = CLOSER_LIMITS.get(frozenset({a.source_type, b.source_type}), MAX_DISTANCE_KM)
    distance = distance_km(a, b)
    return distance if distance <= limit else None


def group_reports(reports: list[Report]) -> list[Event]:
    """Put each report in the nearest event whose earliest report it matches.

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
        nearest: tuple[float, int] | None = None
        for number in (band - 1, band, band + 1):
            for position in bands.get(number, []):
                first = events[position].reports[0]
                if abs(first.longitude - report.longitude) > 1:
                    continue  # a quick check that avoids slow arithmetic
                distance = match_distance(first, report)
                if distance is not None and (nearest is None or (distance, position) < nearest):
                    nearest = (distance, position)
        if nearest:
            events[nearest[1]].reports.append(report)
        else:
            bands.setdefault(band, []).append(len(events))
            events.append(Event(kind=report.kind, reports=[report]))
    return events
