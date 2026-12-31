"""Very heavy rain and strong wind, from Open-Meteo.

This is a weather model, not a measurement. Rain is not a flood, and wind is not
damage. They are only clues. Open-Meteo is free without a key for non-commercial
use.
"""

from datetime import datetime, timedelta, timezone

from collectors.base import Collector, download
from core.models import Report
from core.places import PLACES, Place, km_between

URL = "https://api.open-meteo.com/v1/forecast"
# Starting guesses. Winds of about 75 km/h can break branches and lift roofing.
HEAVY_RAIN_MM = 50  # in 24 hours
STRONG_GUST_KMH = 75
MAX_TOWNS = 100
APART_KM = 60
# Smaller towns where floods or landslides are a known danger.
ALWAYS = {("Kasese", "Uganda"), ("Bundibugyo", "Uganda"), ("Bududa", "Uganda"),
          ("Mbale", "Uganda"), ("Garissa", "Kenya"), ("Beledweyne", "Somalia")}


def choose_towns() -> list[Place]:
    """Towns to watch: the known dangers, then the largest, spread out."""
    chosen: list[Place] = []
    ordered = sorted(PLACES, key=lambda p: ((p.name, p.country) not in ALWAYS, -p.population))
    for place in ordered:
        if len(chosen) == MAX_TOWNS:
            break
        always = (place.name, place.country) in ALWAYS
        if always or all(
            km_between(place.latitude, place.longitude, other.latitude, other.longitude) > APART_KM
            for other in chosen
        ):
            chosen.append(place)
    return chosen


def last_day(hourly: dict, name: str, now: datetime) -> list[float]:
    """The known values from the last 24 hours. Each covers the hour before its time."""
    values = [
        value
        for time, value in zip(hourly["time"], hourly[name])
        if value is not None
        and timedelta(0) <= now - datetime.fromisoformat(time).replace(tzinfo=timezone.utc)
        < timedelta(hours=24)
    ]
    if len(values) < 20:
        raise ValueError(f"only {len(values)} of the last 24 hours have {name}")
    return values


def parse(data: list | dict, towns: list[Place], now: datetime) -> tuple[list[Report], str]:
    """Reports of dangerous weather, and a line about the most extreme towns."""
    answers = data if isinstance(data, list) else [data]
    if len(answers) != len(towns):
        raise ValueError(f"asked about {len(towns)} towns but got {len(answers)} answers")
    reports = []
    wettest = windiest = (-1.0, "")

    def add(town: Place, name: str, kind: str, title: str) -> None:
        reports.append(Report(
            id=f"{name}:{town.country}:{town.name}:{now:%Y%m%dT%H}",
            source="Open-Meteo weather model", source_type="weather", kind=kind, title=title,
            latitude=town.latitude, longitude=town.longitude, observed_at=now,
            url="https://open-meteo.com/",
        ))

    for town, answer in zip(towns, answers):
        rain = sum(last_day(answer["hourly"], "precipitation", now))
        gust = max(last_day(answer["hourly"], "wind_gusts_10m", now))
        wettest, windiest = max(wettest, (rain, town.name)), max(windiest, (gust, town.name))
        if rain >= HEAVY_RAIN_MM:
            add(town, "rain", "flood",
                f"Very heavy rain at {town.name}: about {rain:.0f} mm in 24 hours")
        if gust >= STRONG_GUST_KMH:
            add(town, "wind", "storm",
                f"Strong wind at {town.name}: gusts up to {gust:.0f} km/h in the last 24 hours")
    return reports, (f"{len(towns)} towns over 24 hours. Wettest: {wettest[1]}, {wettest[0]:.0f} mm. "
                     f"Windiest: {windiest[1]}, {windiest[0]:.0f} km/h")


class WeatherCollector(Collector):
    name = "weather"
    source_type = "weather"
    refresh_every = timedelta(hours=3)
    stale_after = timedelta(hours=7)

    def fetch(self) -> list[Report]:
        towns = choose_towns()
        response = download(URL, timeout=60, params={
            "latitude": ",".join(str(town.latitude) for town in towns),
            "longitude": ",".join(str(town.longitude) for town in towns),
            "hourly": "precipitation,wind_gusts_10m",
            "past_days": 1,
            "forecast_days": 1,
            "timezone": "UTC",
        })
        reports, self.looked_at = parse(response.json(), towns, datetime.now(timezone.utc))
        return reports
