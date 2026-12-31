"""The two things proofmap stores: reports, and the events they describe."""

from dataclasses import dataclass, field
from datetime import datetime


@dataclass(frozen=True)
class Report:
    """One item from one source. A report is never edited after it is saved."""

    id: str
    source: str  # who published it, such as "usgs"
    source_type: str  # "sensor", "satellite" or "news"
    kind: str  # "earthquake", "fire" or "flood"
    title: str
    latitude: float
    longitude: float
    observed_at: datetime  # always with a time zone
    url: str = ""


@dataclass
class Event:
    """Reports that seem to describe the same thing."""

    kind: str
    reports: list[Report] = field(default_factory=list)

    @property
    def last_seen(self) -> datetime:
        return max(report.observed_at for report in self.reports)
