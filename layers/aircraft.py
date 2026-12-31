"""Aircraft in the air now, and places where their satellite positioning fails.

Adapted from ShadowBroker (AGPL-3.0): flights.py, military.py and plane_alert.py.
Changed here: one careful sweep of East Africa in place of six world regions, a
second service when the first fails, and grid squares that work south of the
equator (the original rounded towards zero, which merged squares on either side).
"""

import json
import re
import time
from collections import defaultdict
from datetime import datetime, timedelta
from functools import lru_cache
from math import cos, floor, radians
from threading import Lock

from collectors.base import download
from collectors.region import EAST, NORTH, SOUTH, WEST, in_east_africa
from core.places import describe_point
from layers.base import REFERENCE, UTC, Layer, make_item

MILE = 1 / 60  # one nautical mile, in degrees of latitude
RADIUS = 250  # nautical miles, the most these services allow
SERVICES = [
    ("adsb.lol", "https://api.adsb.lol/v2/lat/{lat}/lon/{lon}/dist/{dist}"),
    ("adsb.fi", "https://opendata.adsb.fi/api/v3/lat/{lat}/lon/{lon}/dist/{dist}"),
]
PAUSE = 1.1  # seconds between requests: both services ask for one a second at most

EMERGENCIES = {"7500": "hijack", "7600": "radio failure", "7700": "general emergency"}
HELICOPTERS = {"R22", "R44", "R66", "EC30", "EC35", "EC45", "EC55", "AS50", "AS55", "AS65", "AS32", "B06",
               "B407", "B412", "B429", "B212", "UH1", "MI8", "MI17", "MI24", "MI26", "A109", "A119", "A139",
               "A169", "A189", "BK17", "GAZL", "S76", "S92", "LAMA", "B505"}
MILITARY_JOBS = [
    ("refuelling", ("K35", "K46", "A332", "YY20")),
    ("fighter", ("F16", "F35", "F22", "F15", "F18", "T38", "TEX2", "A10", "J10", "J11", "JF17", "SU27",
                 "SU30", "SU35", "MG29", "MG31", "FA50", "MIR2", "RFAL")),
    ("bomber", ("TU95", "TU16", "TU22", "B52", "B1")),
    ("transport", ("C17", "C5", "C130", "C30", "A400", "V22", "Y20", "Y9", "Y8", "IL76", "A124", "AN12", "C27", "C295")),
    ("surveillance", ("P8", "E3", "E8", "U2", "GX11", "P1", "E767", "E2", "A50", "R135")),
]
DRONES = {"R4", "HALE", "Q4", "Q9", "Q1", "MQ9", "MQ1", "RQ4", "TB2", "HRON", "HERM"}
DRONE_CALLSIGNS = ("FORTE", "GHAWK", "REAPER", "PREDATOR", "BAMS")


@lru_cache
def known_aircraft() -> dict[str, list[str]]:
    """Aircraft whose operator is public knowledge, such as an air force."""
    return json.loads((REFERENCE / "aircraft.json").read_text(encoding="utf-8"))


@lru_cache
def code_blocks() -> list[list]:
    """Blocks of radio codes given to each country by the United Nations aviation agency."""
    return json.loads((REFERENCE / "aircraft_codes.json").read_text(encoding="utf-8"))


def country_of(code: str) -> str:
    try:
        number = int(code, 16)
    except ValueError:
        return ""
    fitting = [(end - start, name) for start, end, name, _ in code_blocks() if start <= number <= end]
    return min(fitting)[1] if fitting else ""


def sweep_points() -> list[tuple[float, float]]:
    """Centres of circles that together cover the whole region."""
    step = RADIUS * MILE * 1.4  # a little less than the square that fits inside a circle
    points, latitude = [], SOUTH + step / 2
    while latitude - step / 2 < NORTH:
        width = step / cos(radians(max(abs(latitude - step / 2), abs(latitude + step / 2))))
        longitude = WEST + width / 2
        while longitude - width / 2 < EAST:
            points.append((round(latitude, 2), round(longitude, 2)))
            longitude += width
        latitude += step
    return points


def classify(plane: dict) -> tuple[str, str]:
    """The kind of flight, and the job a military aircraft does."""
    model = str(plane.get("t") or "").upper()
    callsign = str(plane.get("flight") or "").strip().upper()
    known = known_aircraft().get(str(plane.get("hex", "")).lower())
    helicopter = plane.get("category") == "A7" or model in HELICOPTERS or bool(re.match(r"H(?!25)\d", model))
    if str(plane.get("squawk")) in EMERGENCIES or plane.get("emergency") not in (None, "none", ""):
        return "emergency", ""
    if model in DRONES or callsign.startswith(DRONE_CALLSIGNS) or plane.get("category") == "B6":
        return "drone", ""
    if int(plane.get("dbFlags") or 0) & 1 or (known and known[0] == "military"):
        job = "helicopter" if helicopter else next(
            (job for job, models in MILITARY_JOBS if any(model.startswith(m) for m in models)), "")
        return "military", job
    if known:
        return known[0], ""
    if helicopter:
        return "helicopter", ""
    # Airlines use three letters and a number. A private flight uses its registration.
    registration = str(plane.get("r") or "").replace("-", "").upper()
    if re.match(r"[A-Z]{3}\d", callsign) and callsign != registration:
        return "airline", ""
    return "private", ""


def to_item(plane: dict, service: str, now: datetime) -> dict | None:
    latitude, longitude = plane.get("lat"), plane.get("lon")
    if latitude is None or longitude is None or not in_east_africa(latitude, longitude):
        return None
    if plane.get("t") == "TWR" or str(plane.get("category") or "").startswith("C"):
        return None  # a mast or a car, not an aircraft
    code = str(plane["hex"]).lower().lstrip("~")
    kind, job = classify(plane)
    known = known_aircraft().get(code)
    callsign = str(plane.get("flight") or "").strip()
    height = plane.get("alt_baro")
    if height == "ground":
        height = "on the ground"
    elif isinstance(height, (int, float)):
        height = f"{round(height * 0.3048 / 10) * 10:,} m"
    speed = plane.get("gs")
    age = plane.get("seen_pos") or 0
    return make_item(
        f"aircraft:{code}", callsign or plane.get("r") or f"Aircraft {code}", latitude, longitude,
        subtype=kind, heading=plane.get("track"), seen_at=now - timedelta(seconds=float(age)), source=service,
        url=f"https://globe.adsb.lol/?icao={code}",
        details={
            "Kind": f"{kind}, {job}" if job else kind,
            "Emergency": EMERGENCIES.get(str(plane.get("squawk"))) or (
                plane.get("emergency") if plane.get("emergency") not in (None, "none") else None),
            "Operator": known[1] if known else None,
            "Aircraft type": plane.get("desc") or (known[2] if known else None) or plane.get("t"),
            "Registration": plane.get("r"), "Registered in": country_of(code),
            "Height": height, "Speed": f"{round(speed * 1.852)} km/h" if isinstance(speed, (int, float)) else None,
            "Over": describe_point(latitude, longitude),
        },
    )


class Sky:
    """One sweep, shared by the aircraft and the jamming layers."""

    keep_for = timedelta(seconds=100)

    def __init__(self, pause: float = PAUSE) -> None:
        self.pause = pause
        self.planes: list[tuple[dict, str]] = []
        self.at: datetime | None = None
        self.missed = 0
        self._lock = Lock()

    def look(self) -> list[tuple[dict, str]]:
        with self._lock:
            if self.at and datetime.now(UTC) - self.at < self.keep_for:
                return self.planes
            found: dict[str, tuple[dict, str]] = {}
            failures, points = [], sweep_points()
            down: set[str] = set()
            for latitude, longitude in points:
                for service, address in SERVICES:
                    if service in down:
                        continue
                    time.sleep(self.pause)
                    try:
                        answer = download(address.format(lat=latitude, lon=longitude, dist=RADIUS), timeout=15).json()
                        planes = answer.get("ac") or answer.get("aircraft") or []
                    except Exception as error:
                        failures.append(f"{service}: {error}")
                        if sum(f.startswith(service) for f in failures) >= 2:
                            down.add(service)  # it is struggling, so leave it alone this time
                        continue
                    for plane in planes:
                        if plane.get("hex"):
                            found[plane["hex"]] = (plane, service)
                    break
                else:
                    self.missed += 1
            if len(down) == len(SERVICES):
                raise ConnectionError("; ".join(failures[-2:]))
            self.planes, self.at = list(found.values()), datetime.now(UTC)
            return self.planes


class AircraftLayer(Layer):
    name, title, group = "aircraft", "Aircraft", "Moving now"
    source = "adsb.lol and adsb.fi"
    about = ("Aircraft that volunteers’ receivers can hear. There are few receivers here, so many flights are "
             "missing, above all away from Nairobi, Addis Ababa and the coast.")
    refresh_every = timedelta(minutes=2)
    drop_after = timedelta(minutes=12)

    def __init__(self, sky: Sky) -> None:
        super().__init__()
        self.sky = sky

    def fetch(self) -> list[dict]:
        planes = self.sky.look()
        self.looked_at = f"{len(sweep_points())} overlapping circles, each {RADIUS * 1.852:.0f} km in radius"
        return [item for plane, service in planes if (item := to_item(plane, service, self.sky.at))]


def jammed_squares(planes: list[dict]) -> list[tuple[int, int, int, int]]:
    """Squares of one degree where many aircraft report a poor position.

    Each aircraft says how accurate its own position is, from 0 to 11. Below 8
    is poor. One bad instrument is common, so one is forgiven in each square.
    """
    squares: dict[tuple[int, int], list[int]] = defaultdict(lambda: [0, 0])
    for plane in planes:
        accuracy = plane.get("nac_p")
        if accuracy is None or plane.get("lat") is None or plane.get("lon") is None:
            continue
        if plane.get("alt_baro") == "ground" or plane.get("type") in ("mlat", "tisb_icao"):
            continue
        square = squares[floor(plane["lat"]), floor(plane["lon"])]
        square[0] += 1
        square[1] += accuracy < 8
    return [(lat, lon, total, poor) for (lat, lon), (total, poor) in squares.items()
            if total >= 3 and (poor - 1) / total >= 0.2]


class JammingLayer(Layer):
    name, title, group = "jamming", "GPS jamming", "Moving now"
    source = "Worked out from aircraft"
    about = ("Squares where several aircraft at once say their satellite position is poor. It takes at least three "
             "aircraft in one square, so an empty map here does not mean there is no jamming.")
    refresh_every = timedelta(minutes=2)
    drop_after = timedelta(minutes=30)

    def __init__(self, sky: Sky) -> None:
        super().__init__()
        self.sky = sky

    def fetch(self) -> list[dict]:
        planes = [plane for plane, _ in self.sky.look()]
        self.looked_at = f"{sum(p.get('nac_p') is not None for p in planes)} aircraft that report their accuracy"
        return [
            make_item(f"jamming:{lat}:{lon}", f"Poor GPS, {describe_point(lat + 0.5, lon + 0.5)}", lat + 0.5, lon + 0.5,
                      subtype="jamming", seen_at=self.sky.at, source=self.source,
                      details={"Aircraft in this square": total, "With a poor position": poor},
                      note="Jamming is one cause. Faulty equipment is another.",
                      path=[[lat, lon], [lat, lon + 1], [lat + 1, lon + 1], [lat + 1, lon], [lat, lon]])
            for lat, lon, total, poor in jammed_squares(planes) if in_east_africa(lat + 0.5, lon + 0.5)
        ]
