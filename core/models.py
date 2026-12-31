"""The two things proofmap works with: reports, and the events they describe."""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Report:
    """One item from one source. Only its own source can correct it."""

    id: str
    source: str  # who first published it, such as "Nile Post"
    source_type: str  # "sensor", "satellite", "weather", "health" or "news"
    kind: str  # "earthquake", "fire", "flood", "landslide", "storm", "volcano" or "outbreak"
    title: str
    latitude: float | None  # None for an outbreak, which covers a whole country
    longitude: float | None
    observed_at: datetime  # always with a time zone
    url: str = ""
    summary: str = ""
    # "reported": somebody says so.
    # "measured": an official instrument network recorded it.
    # "reviewed": a specialist then checked the measurement.
    # "confirmed": a health authority confirmed an outbreak.
    trust: str = "reported"
    topic: str = ""  # the disease or the volcano, where there is one
    country: str = ""  # for an outbreak
    status: str = ""  # "over" if the report says that an outbreak has ended


@dataclass
class Event:
    """Reports that seem to describe the same thing."""

    kind: str
    reports: list[Report] = field(default_factory=list)

    @property
    def last_seen(self) -> datetime:
        """When the event itself was last reported. Clues such as rain do not count."""
        return max(report.observed_at for report in self.reports if report.kind == self.kind)

    @property
    def is_over(self) -> bool:
        """True if the latest news of an outbreak is that it has ended."""
        latest = max(self.reports, key=lambda r: (r.observed_at, r.status == "over"))
        return latest.status == "over"

    @property
    def types(self) -> set[str]:
        return {report.source_type for report in self.reports}
