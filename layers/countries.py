"""The countries we watch, with the different codes that sources use for them."""

from dataclasses import dataclass


@dataclass(frozen=True)
class Country:
    name: str
    iso2: str
    iso3: str
    fips: str  # used by GDELT
    latitude: float  # somewhere near the middle of the part we watch
    longitude: float


COUNTRIES = [
    Country("Uganda", "UG", "UGA", "UG", 1.3, 32.4),
    Country("Kenya", "KE", "KEN", "KE", 0.5, 37.9),
    Country("Tanzania", "TZ", "TZA", "TZ", -6.3, 34.8),
    Country("Rwanda", "RW", "RWA", "RW", -2.0, 29.9),
    Country("Burundi", "BI", "BDI", "BY", -3.4, 29.9),
    Country("South Sudan", "SS", "SSD", "OD", 7.3, 30.3),
    Country("Ethiopia", "ET", "ETH", "ET", 8.6, 39.6),
    Country("Eritrea", "ER", "ERI", "ER", 14.9, 39.2),
    Country("Djibouti", "DJ", "DJI", "DJ", 11.8, 42.6),
    Country("Somalia", "SO", "SOM", "SO", 5.2, 46.2),
    Country("Sudan", "SD", "SDN", "SU", 12.9, 30.2),
    Country("Democratic Republic of the Congo", "CD", "COD", "CG", -2.9, 28.4),
]
BY_ISO3 = {country.iso3: country for country in COUNTRIES}
