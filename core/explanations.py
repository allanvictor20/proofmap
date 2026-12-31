"""The other half of honesty: what else it could be, and what we lack."""

from core.models import Event

# What else could cause a report when nothing but instruments has seen it.
OTHER_CAUSES = {
    "fire": [
        "A farmer clearing a field",
        "A factory or other hot industrial site",
        "A volcano",
    ],
    "earthquake": ["An explosion at a mine or quarry"],
}

# The kinds of source that would help confirm each kind of event.
HELPFUL_SOURCES = {
    "fire": {"satellite": "satellite detections", "news": "news reports"},
    "earthquake": {"sensor": "sensor readings", "news": "news reports"},
}


def other_explanations(event: Event) -> list[str]:
    """Once a news report agrees, the other causes no longer fit well."""
    if any(report.source_type == "news" for report in event.reports):
        return []
    return OTHER_CAUSES.get(event.kind, [])


def missing_evidence(event: Event, collected: set[str]) -> list[str]:
    """Separate "we looked and found none" from "we do not look there yet"."""
    present = {report.source_type for report in event.reports}
    gaps = []
    for source_type, label in HELPFUL_SOURCES.get(event.kind, {}).items():
        if source_type in present:
            continue
        if source_type in collected:
            gaps.append(f"No {label} found")
        else:
            gaps.append(f"No {label}, because proofmap does not collect them yet")
    return gaps
