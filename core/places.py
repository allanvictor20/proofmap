"""Find which town a text is about, and which town a point is near."""

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from math import asin, cos, floor, radians, sin, sqrt
from pathlib import Path

EARTH_RADIUS_KM = 6371


@dataclass(frozen=True)
class Place:
    name: str
    country: str
    latitude: float
    longitude: float
    population: int


PLACES = [
    Place(**row)
    for row in json.loads((Path(__file__).parent.parent / "data" / "places.json").read_text())
]
BY_NAME: dict[str, list[Place]] = {}
for _place in PLACES:
    BY_NAME.setdefault(_place.name.lower(), []).append(_place)

# Towns that share a name with an ordinary word, a person, a brand or a place
# outside East Africa. They count only next to a clue, such as "in Same".
NEEDS_CLUE = {
    "same", "hola", "kira", "lira", "puma", "sake", "soni", "tala", "moyo", "beni",
    "gombe", "luanda", "mena", "poli", "magu", "waka", "leer", "kora", "gazi", "bor",
    "aden", "kole", "sega", "rodi", "pepa", "doka", "dolo", "embu", "goba", "mojo",
    "molo", "maua", "wote", "bute", "makutano", "majengo", "victoria", "central",
    "university", "industrial", "airport", "market", "mission", "station", "hope",
}
COUNTRY_WORDS: dict[str, str | None] = {
    "burundi": "Burundi", "djibouti": "Djibouti", "eritrea": "Eritrea",
    "ethiopia": "Ethiopia", "kenya": "Kenya", "malawi": "Malawi", "rwanda": "Rwanda",
    "south sudan": "South Sudan", "sudan": "Sudan", "somalia": "Somalia",
    "tanzania": "Tanzania", "uganda": "Uganda", "yemen": "Yemen", "zambia": "Zambia",
    "congo": "Democratic Republic of the Congo", "drc": "Democratic Republic of the Congo",
    "dr congo": "Democratic Republic of the Congo",
    "democratic republic of the congo": "Democratic Republic of the Congo",
    # These contain a country's name but mean something else.
    "republic of the congo": None, "congo-brazzaville": None, "congo republic": None,
    "crimean-congo": None,
}
BEFORE = r"(?:\b(?:in|at|near|around|outside|from|of|hits?|hit by|ravages?|rocks?|guts)\s+)"
AFTER = (r"(?:\s+(?:district|town|city|county|municipality|market|region|state|zone|"
         r"sub-?county|central|east|west|north|south|slum|division|village|area)\b)")
# Longest names first, so "Fort Portal" is found before a shorter name inside it.
_NAMES = re.compile(
    r"\b(" + "|".join(sorted((re.escape(p.name) for p in PLACES), key=len, reverse=True)) + r")\b",
    re.IGNORECASE,
)


_COUNTRIES = re.compile(
    # Longest first, so "south sudan" is not read as "sudan".
    r"\b(" + "|".join(sorted(COUNTRY_WORDS, key=len, reverse=True)) + r")\b", re.IGNORECASE)


def countries_in_order(text: str) -> list[str]:
    """The countries a text names, in the order it names them."""
    found = (COUNTRY_WORDS[match.group(1).lower()] for match in _COUNTRIES.finditer(text))
    return list(dict.fromkeys(country for country in found if country))


def countries_in(text: str) -> set[str]:
    return set(countries_in_order(text))


def find_place(title: str, summary: str = "", home: str | None = None) -> Place | None:
    """The town a story is most likely about, or None. None is a fine answer:
    a missing dot is better than a dot in the wrong country."""
    named = countries_in(f"{title} {summary}")
    best: tuple[tuple, Place] | None = None
    for in_title, text in ((True, title), (False, summary)):
        for match in _NAMES.finditer(text):
            word = match.group(1)
            if not word[0].isupper():
                continue
            clue = bool(
                re.search(BEFORE + "$", text[:match.start()], re.IGNORECASE)
                or re.match(AFTER, text[match.end():], re.IGNORECASE)
            )
            if word.lower() in NEEDS_CLUE and not (
                re.match(r"\s+(?:district|town|city|county)\b", text[match.end():], re.IGNORECASE)
                or (clue and re.match(r"\s*(?:[,.;:!?]|$)", text[match.end():]))
            ):
                continue
            options = BY_NAME[word.lower()]
            if named:
                options = [place for place in options if place.country in named]
            at_home = [place for place in options if place.country == home]
            options = at_home or options
            if not options:
                continue
            if len({place.country for place in options}) > 1:
                continue  # two countries fit, so we do not guess
            place = max(options, key=lambda p: p.population)
            score = (clue, in_title, -match.start())
            if best is None or score > best[0]:
                best = (score, place)
    return best[1] if best else None


def km_between(lat_a: float, lon_a: float, lat_b: float, lon_b: float) -> float:
    """Distance along the Earth's surface (the haversine formula)."""
    half_lat = radians(lat_b - lat_a) / 2
    half_lon = radians(lon_b - lon_a) / 2
    h = sin(half_lat) ** 2 + cos(radians(lat_a)) * cos(radians(lat_b)) * sin(half_lon) ** 2
    return 2 * EARTH_RADIUS_KM * asin(sqrt(min(1.0, h)))


_SQUARES: dict[tuple[int, int], list[Place]] = {}
for _place in PLACES:
    _SQUARES.setdefault((floor(_place.latitude), floor(_place.longitude)), []).append(_place)


@lru_cache(maxsize=50_000)
def describe_point(latitude: float, longitude: float) -> str | None:
    """Such as "12 km from Gulu, Uganda". None if no known town is near."""
    row, column = floor(latitude), floor(longitude)
    nearby = [
        place
        for r in (row - 1, row, row + 1)
        for c in (column - 1, column, column + 1)
        for place in _SQUARES.get((r, c), [])
    ]
    if not nearby:
        return None
    measured = sorted(
        ((km_between(latitude, longitude, p.latitude, p.longitude), p) for p in nearby),
        key=lambda pair: pair[0],
    )
    distance, place = measured[0]
    if distance >= 3:
        # Out of town, a place people have heard of is more useful than a hamlet.
        distance, place = next((m for m in measured if m[1].population >= 10_000), measured[0])
    town = f"{place.name}, {place.country}"
    return town if distance < 3 else f"{distance:.0f} km from {town}"
