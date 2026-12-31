"""What every collector shares: one job, and honesty about failure."""

from abc import ABC, abstractmethod
from datetime import datetime, timedelta, timezone

from core.models import Report


class Collector(ABC):
    name: str
    source_type: str  # "sensor", "satellite" or "news"
    refresh_every = timedelta(minutes=5)
    stale_after = timedelta(hours=1)

    def __init__(self) -> None:
        self.reports: list[Report] = []
        self.last_success: datetime | None = None
        self.last_error: str | None = None

    @abstractmethod
    def fetch(self) -> list[Report]:
        """Get the newest reports from the source, or raise an error."""

    def refresh(self) -> list[Report]:
        """Fetch new reports. If that fails, keep the last good ones."""
        try:
            self.reports = self.fetch()
        except Exception as error:  # one broken source must not stop the rest
            self.last_error = f"{type(error).__name__}: {error}"
        else:
            self.last_success = datetime.now(timezone.utc)
            self.last_error = None
        return self.reports

    def status(self, now: datetime | None = None) -> str:
        """"no data" is not the same as "nothing happened"."""
        now = now or datetime.now(timezone.utc)
        if self.last_success is None:
            return "no data" if self.last_error else "loading"
        return "stale" if now - self.last_success > self.stale_after else "fresh"
