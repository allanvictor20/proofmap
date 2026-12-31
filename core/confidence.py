"""Say how sure we are about an event, and why."""

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from math import exp

from core.models import Event, Report

OLD_AFTER = timedelta(hours=24)
OUTBREAK_OLD_AFTER = timedelta(days=30)  # health notices are not daily
# Starting guesses for spotting copies.
SAME_TITLE = 0.6  # share of all words that both titles use
SAME_TEXT = 0.3  # share of the shorter text's three-word phrases found in the other
AGENCIES = ("reuters", "afp", "associated press", "xinhua", "bbc news", "anadolu")
# A satellite match is set aside if it had more than this chance of being luck.
MAX_LUCK = 0.15


@dataclass
class Assessment:
    confidence: str  # "low", "medium" or "high"
    is_old: bool
    reasons: list[str]
    independent_reports: list[Report]
    copies: list[Report]
    set_aside: list[Report]


def _count(number: int, thing: str) -> str:
    return f"{number} {thing}{'' if number == 1 else 's'}"


def _date(moment: datetime) -> str:
    return f"{moment.day} {moment:%B %Y}"


def _words(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def _phrases(text: str) -> set[tuple[str, ...]]:
    words = _words(text)
    return {tuple(words[i:i + 3]) for i in range(len(words) - 2)}


def _agency(report: Report) -> str | None:
    text = f"{report.source} {report.title} {report.summary}".lower()
    return next((name for name in AGENCIES if re.search(rf"\b{name}\b", text)), None)


def same_publisher(a: Report, b: Report) -> bool:
    def simple(name: str) -> str:
        name = re.sub(r"\(.*?\)", "", name.lower())
        return re.sub(r"^the |[^a-z0-9]", "", name)
    return simple(a.source) == simple(b.source)


def looks_copied(a: Report, b: Report) -> bool:
    """True if two news stories seem to come from one original."""
    if a.source_type != "news" or b.source_type != "news":
        return False
    if _agency(a) and _agency(a) == _agency(b):
        return True
    title_a, title_b = set(_words(a.title)), set(_words(b.title))
    if title_a and title_b and len(title_a & title_b) / len(title_a | title_b) >= SAME_TITLE:
        return True
    text_a, text_b = _phrases(a.summary), _phrases(b.summary)
    shorter = min(len(text_a), len(text_b))
    return shorter >= 5 and len(text_a & text_b) / shorter >= SAME_TEXT


def luck(other_heat_within_50_km: int) -> float:
    """The chance that some heat falls within 10 km of a town by luck alone.

    A 10 km circle covers 1/25 of a 50 km circle, so on average it catches
    1/25 of the heat there. The formula turns that average into a chance.
    """
    return 1 - exp(-other_heat_within_50_km / 25)


def assess(event: Event, now: datetime, other_heat_within_50_km: int = 0) -> Assessment:
    independent: list[Report] = []
    copies: list[Report] = []
    set_aside: list[Report] = []
    news = [report for report in event.reports if report.source_type == "news"]
    heat_may_be_luck = bool(news) and luck(other_heat_within_50_km) > MAX_LUCK

    for report in sorted(event.reports, key=lambda r: (r.observed_at, r.id)):
        if heat_may_be_luck and report.source_type == "satellite":
            set_aside.append(report)
        elif any(same_publisher(report, kept) or looks_copied(report, kept) for kept in independent):
            copies.append(report)
        else:
            independent.append(report)

    types = {report.source_type for report in independent}
    trusts = {report.trust for report in event.reports}
    if event.kind == "outbreak":
        # Several papers can repeat one rumour, and a false alarm does real harm.
        # So only a health authority can lift an outbreak above low.
        confidence = "high" if "confirmed" in trusts else "low"
    elif "reviewed" in trusts or (len(independent) >= 3 and len(types) >= 2):
        confidence = "high"
    elif "measured" in trusts or len(independent) >= 2:
        confidence = "medium"
    else:
        confidence = "low"

    names = list(dict.fromkeys(report.source for report in independent))
    reasons = [f"{_count(len(independent), 'independent source')}: {', '.join(names)}"]
    if event.is_over:
        ending = max((r for r in event.reports if r.status == "over"), key=lambda r: r.observed_at)
        reasons.append(f"Reported over by {ending.source}, on {_date(ending.observed_at)}")
    if "confirmed" in trusts:
        notice = max((r for r in event.reports if r.trust == "confirmed"), key=lambda r: r.observed_at)
        reasons.append(f"Confirmed by the {notice.source}, whose latest notice is from "
                       f"{_date(notice.observed_at)}. Things may have changed since")
    elif event.kind == "outbreak":
        reasons.append("Not confirmed by a health authority that we follow, so it stays at low")
    if "reviewed" in trusts:
        reasons.append("Measured by an official network and checked by a specialist")
    elif "measured" in trusts:
        reasons.append("Measured automatically by an official network, not yet checked")
    if copies:
        reasons.append(f"{_count(len(copies), 'repeated or copied report')} not counted")
    if set_aside:
        reasons.append(
            f"Satellite heat not counted: {other_heat_within_50_km} other hot spots lie within "
            "50 km, so this match may be luck")
    if len(types) == 1 and trusts == {"reported"}:
        reasons.append(f"Weakness: all the evidence is of one type ({types.pop()})")
    limit = OUTBREAK_OLD_AFTER if event.kind == "outbreak" else OLD_AFTER
    is_old = now - event.last_seen > limit
    if is_old:
        reasons.append("No new reports in the last " + ("30 days" if limit.days > 1 else "24 hours"))
    return Assessment(confidence, is_old or event.is_over, reasons, independent, copies, set_aside)
