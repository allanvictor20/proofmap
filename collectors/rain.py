"""Very heavy rain, which can cause floods, from Open-Meteo.

This is a weather model, not a measurement, and rain is not a flood. It is only
a clue. Open-Meteo is free without a key for non-commercial use.
"""

from datetime import datetime, timedelta, timezone

from collectors.base import Collector, download
from core.models import Report
from core.places import PLACES, Place, km_between

URL = "https://api.open-meteo.com/v1/forecast"
HEAVY_MM = 50  # in 24 hours; a common mark for "very heavy". A starting guess.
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


def parse(data: list | dict, towns: list[Place], now: datetime) -> tuple[list[Report], str]:
    """Reports of heavy rain, and a line about the wettest town."""
    answers = data if isinstance(data, list) else [data]
    if len(answers) != len(towns):
        raise ValueError(f"asked about {len(towns)} towns but got {len(answers)} answers")
    reports = []
    wettest = (-1.0, "")
    for town, answer in zip(towns, answers):
        hourly = answer["hourly"]
        # Each amount covers the hour that ends at its time.
        amounts = [
            amount
            for time, amount in zip(hourly["time"], hourly["precipitation"])
            if amount is not None
            and timedelta(0) <= now - datetime.fromisoformat(time).replace(tzinfo=timezone.utc)
            < timedelta(hours=24)
        ]
        if len(amounts) < 20:
            raise ValueError(f"only {len(amounts)} of the last 24 hours are known for {town.name}")
        total = sum(amounts)
        wettest = max(wettest, (total, town.name))
        if total < HEAVY_MM:
            continue
        reports.append(Report(
            id=f"rain:{town.country}:{town.name}:{now:%Y%m%dT%H}",
            source="Open-Meteo weather model",
            source_type="weather",
            kind="flood",
            title=f"Very heavy rain at {town.name}: about {total:.0f} mm in 24 hours",
            latitude=town.latitude,
            longitude=town.longitude,
            observed_at=now,
            url="https://open-meteo.com/",
        ))
    return reports, f"{len(towns)} towns, the wettest being {wettest[1]} with {wettest[0]:.0f} mm in 24 hours"


class RainCollector(Collector):
    name = "heavy rain"
    source_type = "weather"
    refresh_every = timedelta(hours=3)
    stale_after = timedelta(hours=7)

    def fetch(self) -> list[Report]:
        towns = choose_towns()
        response = download(URL, timeout=60, params={
            "latitude": ",".join(str(town.latitude) for town in towns),
            "longitude": ",".join(str(town.longitude) for town in towns),
            "hourly": "precipitation",
            "past_days": 1,
            "forecast_days": 1,
            "timezone": "UTC",
        })
        reports, self.looked_at = parse(response.json(), towns, datetime.now(timezone.utc))
        return reports
