"""The two things proofmap works with: reports, and the events they describe."""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Report:
    """One item from one source. Only its own source can correct it."""

    id: str
    source: str  # who first published it, such as "Nile Post"
    source_type: str  # "sensor", "satellite", "weather" or "news"
    kind: str  # "earthquake", "fire", "flood" or "landslide"
    title: str
    latitude: float
    longitude: float
    observed_at: datetime  # always with a time zone
    url: str = ""
    summary: str = ""
    # "reported": somebody says so.
    # "measured": an official instrument network recorded it.
    # "reviewed": a specialist then checked the measurement.
    trust: str = "reported"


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
    def types(self) -> set[str]:
        return {report.source_type for report in self.reports}
