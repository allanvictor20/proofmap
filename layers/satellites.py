"""Satellites passing over East Africa now.

Adapted from ShadowBroker (AGPL-3.0): satellites.py. Orbits come from CelesTrak,
which asks people not to download them often, so they are saved for 12 hours.
"""

import json
import re
from datetime import datetime, timedelta, timezone
from functools import lru_cache
from math import atan2, cos, degrees, hypot, pi, radians, sqrt, tan, atan

from sgp4.api import WGS72, Satrec, jday

from collectors.base import download
from collectors.region import in_east_africa
from core.places import describe_point
from layers.base import REFERENCE, UTC, Layer, make_item, saved_json

GROUPS = {"military": "military", "radar": "radar imaging", "resource": "Earth observation", "weather": "weather",
          "gnss": "navigation", "science": "science", "stations": "space station"}
MISSIONS = {
    "military_recon": "spy", "sigint": "spy", "military_sar": "spy", "early_warning": "military",
    "military_comms": "military", "navigation": "navigation", "commercial_imaging": "Earth observation",
    "sar": "radar imaging", "space_station": "space station", "constellation": "internet", "starlink": "internet",
}
FIELDS = ("OBJECT_NAME", "NORAD_CAT_ID", "EPOCH", "MEAN_MOTION", "ECCENTRICITY", "INCLINATION",
          "RA_OF_ASC_NODE", "ARG_OF_PERICENTER", "MEAN_ANOMALY", "BSTAR")


@lru_cache
def known_satellites() -> list[list[str]]:
    return json.loads((REFERENCE / "satellites.json").read_text(encoding="utf-8"))


def get_orbits() -> list[dict]:
    """Each group is saved by itself, because CelesTrak refuses a group asked for twice in two hours."""
    orbits: dict[int, dict] = {}
    failure = None
    for group, purpose in GROUPS.items():
        address = f"https://celestrak.org/NORAD/elements/gp.php?GROUP={group}&FORMAT=json"
        try:
            rows = saved_json(f"orbits-{group}", timedelta(hours=12), lambda: download(address).json())
        except Exception as error:
            failure = error
            continue
        for row in rows:
            orbits.setdefault(row["NORAD_CAT_ID"], {**{f: row[f] for f in FIELDS}, "purpose": purpose})
    if not orbits:
        raise failure
    return list(orbits.values())


def load_orbit(row: dict) -> Satrec:
    epoch = datetime.fromisoformat(row["EPOCH"]).replace(tzinfo=timezone.utc)
    day, fraction = jday(epoch.year, epoch.month, epoch.day, epoch.hour, epoch.minute,
                         epoch.second + epoch.microsecond / 1e6)
    satellite = Satrec()
    satellite.sgp4init(
        WGS72, "i", int(row["NORAD_CAT_ID"]) % 100000, day + fraction - 2433281.5, float(row["BSTAR"]), 0.0, 0.0,
        float(row["ECCENTRICITY"]), radians(float(row["ARG_OF_PERICENTER"])), radians(float(row["INCLINATION"])),
        radians(float(row["MEAN_ANOMALY"])), float(row["MEAN_MOTION"]) * 2 * pi / 1440,
        radians(float(row["RA_OF_ASC_NODE"])))
    return satellite


def position(satellite: Satrec, now: datetime) -> tuple[float, float, float] | None:
    """Latitude, longitude and height in km of the point beneath a satellite."""
    day, fraction = jday(now.year, now.month, now.day, now.hour, now.minute, now.second + now.microsecond / 1e6)
    error, (x, y, z), _ = satellite.sgp4(day, fraction)
    if error:
        return None
    centuries = (day + fraction - 2451545.0) / 36525
    turned = radians((280.46061837 + 360.98564736629 * (day + fraction - 2451545.0)
                      + 0.000387933 * centuries ** 2) % 360)
    longitude = (degrees(atan2(y, x) - turned) + 180) % 360 - 180
    from_axis = hypot(x, y)
    # The Earth is slightly flat, which moves the point by up to 0.2 degrees.
    latitude = degrees(atan(tan(atan2(z, from_axis)) / (1 - 0.00669438)))
    return latitude, longitude, sqrt(x * x + y * y + z * z) - 6371


def identify(name: str, purpose: str) -> tuple[str, str, str, str]:
    """Purpose, description, country and a page to read, from a satellite's name."""
    padded = " " + re.sub(r"[-()]", " ", name.upper()) + " "
    for known, country, mission, description, page in known_satellites():
        if f" {known.replace('-', ' ')}" in padded:
            return MISSIONS.get(mission, purpose), description, country, page
    return purpose, "", "", ""


class SatelliteLayer(Layer):
    name, title, group = "satellites", "Satellites overhead", "Moving now"
    source = "CelesTrak"
    about = "Where satellites are now, worked out from their published orbits. Starlink is left out: there are thousands."
    refresh_every = timedelta(minutes=1)
    drop_after = timedelta(minutes=5)

    def __init__(self) -> None:
        super().__init__()
        self._loaded: list[tuple[dict, Satrec]] = []
        self._loaded_at: datetime | None = None

    def fetch(self) -> list[dict]:
        now = datetime.now(UTC)
        if self._loaded_at is None or now - self._loaded_at > timedelta(hours=12):
            rows = get_orbits()
            self._loaded = [(row, load_orbit(row)) for row in rows]
            self._loaded_at = now
        self.looked_at = f"{len(self._loaded):,} satellites"
        items = []
        for row, satellite in self._loaded:
            place = position(satellite, now)
            if place is None or not in_east_africa(place[0], place[1]):
                continue
            later = position(satellite, now + timedelta(seconds=30))
            heading = None
            if later:
                east = (later[1] - place[1]) * cos(radians(place[0]))
                heading = round(degrees(atan2(east, later[0] - place[0])) % 360)
            purpose, description, country, page = identify(row["OBJECT_NAME"], row["purpose"])
            items.append(make_item(
                f"satellite:{row['NORAD_CAT_ID']}", row["OBJECT_NAME"].title(), round(place[0], 3), round(place[1], 3),
                subtype=purpose, heading=heading, seen_at=now, source=self.source,
                url=page or f"https://celestrak.org/satcat/table-satcat.php?CATNR={row['NORAD_CAT_ID']}",
                details={"Purpose": purpose, "Description": description, "Country": country,
                         "Height": f"{place[2]:,.0f} km", "Above": describe_point(place[0], place[1])}))
        return items
