"""The other half of honesty: what else it could be, and what we lack."""

from core.confidence import Assessment
from core.models import Event

# What else could cause a report when only instruments have noticed it.
OTHER_CAUSES = {
    "fire": [
        "A farmer clearing a field",
        "A factory or other hot industrial site",
        "A volcano",
    ],
    "earthquake": ["An explosion at a mine or quarry"],
    "volcano": ["A bush fire on the slopes"],
    "storm": ["Wind that did no damage", "An error in the weather model"],
    "flood": ["Heavy rain that drained away without flooding", "An error in the weather model"],
}
# What else could be true when only news has reported it.
ONLY_NEWS = ["An old story published again", "A mistake about the place or the details"]

UNCONFIRMED_OUTBREAK = [
    "A suspected case that tests later rule out",
    "An old story published again",
]

# The kinds of source that would help confirm each kind of event.
HELPFUL_SOURCES = {
    "fire": {"satellite": "satellite detections of heat", "news": "news reports"},
    "earthquake": {"sensor": "sensor readings", "news": "news reports"},
    "flood": {"weather": "signs of heavy rain", "river": "river levels", "news": "news reports"},
    "volcano": {"satellite": "satellite detections of heat", "news": "news reports"},
    "outbreak": {"health": "notices from the World Health Organization", "news": "news reports"},
    "storm": {"weather": "signs of strong wind", "news": "news reports"},
    "landslide": {"weather": "signs of heavy rain", "ground": "ground measurements", "news": "news reports"},
}


def other_explanations(event: Event, assessment: Assessment) -> list[str]:
    if assessment.confidence == "high" or event.is_over:
        return []
    if event.kind == "outbreak":
        return UNCONFIRMED_OUTBREAK
    counted = {report.source_type for report in assessment.independent_reports}
    if counted == {"news"}:
        return ONLY_NEWS if assessment.confidence == "low" else []
    if "news" in counted:
        return []
    return OTHER_CAUSES.get(event.kind, [])


def missing_evidence(event: Event, collected: set[str]) -> list[str]:
    """Separate "we looked and found none" from "we do not look there yet"."""
    gaps = []
    for source_type, label in HELPFUL_SOURCES.get(event.kind, {}).items():
        if source_type in event.types:
            continue
        if source_type in collected:
            gaps.append(f"No {label} found")
        else:
            gaps.append(f"No {label}, because proofmap does not collect them yet")
    return gaps
