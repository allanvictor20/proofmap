"""What every collector shares: one job, and honesty about failure."""

from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone

import httpx

from core.models import Report
from core.store import Store

HEADERS = {"User-Agent": "proofmap/0.1 (+https://github.com/allanvictor20/proofmap)"}


def download(url: str, timeout: float = 30, extra_headers: dict | None = None, **options) -> httpx.Response:
    headers = {**HEADERS, **(extra_headers or {})}
    response = httpx.get(url, timeout=timeout, headers=headers, follow_redirects=True, **options)
    response.raise_for_status()
    return response


class Collector(ABC):
    name: str
    source_type: str  # "sensor", "satellite", "weather" or "news"
    refresh_every = timedelta(minutes=5)
    stale_after = timedelta(hours=1)

    def __init__(self) -> None:
        self.last_success: datetime | None = None
        self.last_error: str | None = None
        self.looked_at: str | None = None  # so "none found" can be believed
        self.note: str | None = None  # anything else people should know

    @abstractmethod
    def fetch(self) -> list[Report]:
        """Get the newest reports from the source, or raise an error."""

    def refresh(self, store: Store) -> None:
        """Fetch and save new reports. If that fails, the saved ones remain."""
        now = datetime.now(timezone.utc)
        try:
            store.save(self.name, self.fetch(), now)
        except Exception as error:  # one broken source must not stop the rest
            self.last_error = f"{type(error).__name__}: {error}"
        else:
            self.last_success = now
            self.last_error = None

    def status(self, now: datetime | None = None) -> str:
        """"no data" is not the same as "nothing happened"."""
        now = now or datetime.now(timezone.utc)
        if self.last_success is None:
            return "no data" if self.last_error else "loading"
        return "stale" if now - self.last_success > self.stale_after else "fresh"
