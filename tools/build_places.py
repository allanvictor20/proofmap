"""Build data/places.json, the list of towns proofmap knows.

Only needed to rebuild the list: pip install geonamescache
The data comes from GeoNames (https://www.geonames.org), licence CC BY 4.0.
"""

import json
import unicodedata
from pathlib import Path

import geonamescache

from collectors.region import in_east_africa

COUNTRIES = {
    "BI": "Burundi", "CD": "Democratic Republic of the Congo", "DJ": "Djibouti",
    "ER": "Eritrea", "ET": "Ethiopia", "KE": "Kenya", "MW": "Malawi",
    "RW": "Rwanda", "SD": "Sudan", "SO": "Somalia", "SS": "South Sudan",
    "TZ": "Tanzania", "UG": "Uganda", "YE": "Yemen", "ZM": "Zambia",
}


def plain(name: str) -> str:
    """Remove accents, because newspapers rarely print them."""
    letters = unicodedata.normalize("NFKD", name)
    return "".join(c for c in letters if c.isascii()).strip()


def build() -> list[dict]:
    cities = geonamescache.GeonamesCache(min_city_population=500).get_cities().values()
    places = {}
    for city in sorted(cities, key=lambda c: -c["population"]):
        if city["countrycode"] not in COUNTRIES:
            continue
        if not in_east_africa(city["latitude"], city["longitude"]):
            continue
        name = plain(city["name"])
        if len(name) < 3:
            continue
        country = COUNTRIES[city["countrycode"]]
        places.setdefault((name, country), {
            "name": name, "country": country,
            "latitude": round(city["latitude"], 4), "longitude": round(city["longitude"], 4),
            "population": city["population"],
        })
    return list(places.values())


if __name__ == "__main__":
    target = Path(__file__).parent.parent / "data" / "places.json"
    rows = ",\n".join(json.dumps(place) for place in build())
    target.write_text(f"[\n{rows}\n]\n")
    print(f"Wrote {rows.count(chr(10)) + 1} places to {target}")
