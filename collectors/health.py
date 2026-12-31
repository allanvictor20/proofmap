"""Outbreaks confirmed by the World Health Organization. No key needed.

Its Disease Outbreak News covers serious or unusual outbreaks, not every one. It
rarely says that an outbreak has ended, so its notices must be read with their
date.
"""

import re
from datetime import datetime, timedelta, timezone

from collectors.base import Collector, download
from core.diseases import disease_in, without_diseases
from core.models import Report
from core.places import countries_in

URL = ("https://www.who.int/api/news/diseaseoutbreaknews"
       "?$orderby=PublicationDate%20desc&$top=20")
PAGE = "https://www.who.int/emergencies/disease-outbreak-news/item"


def parse(data: dict, now: datetime) -> tuple[list[Report], str]:
    notices = data["value"]
    if not notices:
        raise ValueError("the list has no notices")
    dates = [datetime.fromisoformat(n["PublicationDate"].replace("Z", "+00:00")) for n in notices]
    newest = max(dates)
    if now - newest > timedelta(days=90):
        raise ValueError(f"the newest notice is from {newest:%d %B %Y}")

    reports = []
    for notice, published in zip(notices, dates):
        title = " ".join((notice["Title"] or "").split())
        # Titles look like "Cholera - Kenya", with or without both spaces.
        parts = re.split(r"\s*[-\u2013\u2014]\s+", title)
        disease = disease_in(title)
        if disease is None or len(parts) < 2:
            continue
        for country in sorted(countries_in(without_diseases(parts[-1]))):
            path = notice.get("ItemDefaultUrl") or ""
            reports.append(Report(
                id=f"who:{path or title}:{country}",
                source="World Health Organization", source_type="health", kind="outbreak",
                title=title, latitude=None, longitude=None, observed_at=published,
                url=PAGE + path if path else "", trust="confirmed", topic=disease, country=country,
            ))
    return reports, f"{len(notices)} notices, the newest from {newest:%d %B %Y}"


class HealthCollector(Collector):
    name = "health notices"
    source_type = "health"
    refresh_every = timedelta(hours=6)
    stale_after = timedelta(days=1)

    def fetch(self) -> list[Report]:
        reports, self.looked_at = parse(download(URL, timeout=60).json(), datetime.now(timezone.utc))
        return reports
