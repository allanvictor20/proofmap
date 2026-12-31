"""Say how sure we are about an event, and why."""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta

from core.models import Event, Report

COPY_THRESHOLD = 0.6  # share of words in common; a starting guess
OLD_AFTER = timedelta(hours=24)


@dataclass
class Assessment:
    confidence: str  # "low", "medium" or "high"
    is_old: bool
    reasons: list[str]
    independent_reports: list[Report]
    copies: list[Report]


def _words(text: str) -> set[str]:
    return set(re.findall(r"\w+", text.lower()))


def _count(number: int, thing: str) -> str:
    return f"{number} {thing}{'' if number == 1 else 's'}"


def looks_copied(a: Report, b: Report) -> bool:
    """True if two news titles share most of their words."""
    if a.source_type != "news" or b.source_type != "news":
        return False
    words_a, words_b = _words(a.title), _words(b.title)
    if not words_a or not words_b:
        return False
    return len(words_a & words_b) / len(words_a | words_b) >= COPY_THRESHOLD


def assess(event: Event, now: datetime) -> Assessment:
    independent: list[Report] = []
    copies: list[Report] = []
    for report in sorted(event.reports, key=lambda r: (r.observed_at, r.id)):
        repeated = any(
            report.source == kept.source or looks_copied(report, kept)
            for kept in independent
        )
        (copies if repeated else independent).append(report)

    types = {report.source_type for report in independent}
    if len(independent) >= 3 and len(types) >= 2:
        confidence = "high"
    elif len(independent) >= 2:
        confidence = "medium"
    else:
        confidence = "low"

    reasons = [f"{_count(len(independent), 'independent source')}: "
               + ", ".join(report.source for report in independent)]
    if copies:
        reasons.append(f"{_count(len(copies), 'repeated or copied report')} not counted")
    if len(types) == 1:
        reasons.append(f"Weakness: every source is of one type ({types.pop()})")
    is_old = now - event.last_seen > OLD_AFTER
    if is_old:
        reasons.append("No new reports in the last 24 hours")
    return Assessment(confidence, is_old, reasons, independent, copies)
