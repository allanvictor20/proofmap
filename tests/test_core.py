from datetime import datetime, timedelta, timezone

import pytest

from core.confidence import assess, looks_copied, same_publisher
from core.explanations import missing_evidence, other_explanations
from core.grouping import group_reports
from core.models import Report

START = datetime(2027, 1, 1, 10, 0, tzinfo=timezone.utc)
SOON = START + timedelta(hours=2)


def report(id, source, source_type, title, minutes=0, latitude=2.77, longitude=32.30,
           kind="fire", summary="", trust="reported"):
    return Report(id, source, source_type, kind, title, latitude, longitude,
                  START + timedelta(minutes=minutes), summary=summary, trust=trust)


SATELLITE = report("1", "NASA satellite", "satellite", "Strong heat seen from space")
NEWS = report("2", "Paper A", "news", "Fire destroys stalls at Gulu main market", 40)
COPY = report("3", "Paper B", "news", "Fire destroys stalls at Gulu main market today", 75)
OTHER = report("4", "Radio C", "news", "Traders count losses after overnight blaze", 90)


def only_event(*reports):
    [event] = group_reports(list(reports))
    return event


def confidence(*reports, **options):
    return assess(only_event(*reports), SOON, **options).confidence


def test_the_gulu_story():
    """Low with one source, medium with two, and no higher for a copy."""
    assert confidence(SATELLITE) == "low"
    assert confidence(SATELLITE, NEWS) == "medium"
    assert confidence(SATELLITE, NEWS, COPY) == "medium"
    assert confidence(SATELLITE, NEWS, COPY, OTHER) == "high"


def test_one_source_repeating_itself_is_not_new_evidence():
    assert confidence(SATELLITE, report("5", "NASA satellite", "satellite", "Heat", 30)) == "low"


def test_a_match_with_common_heat_may_be_luck():
    """In the burning season, some heat near a town proves nothing."""
    assert confidence(SATELLITE, NEWS, other_heat_within_50_km=1) == "medium"
    result = assess(only_event(SATELLITE, NEWS), SOON, other_heat_within_50_km=30)
    assert result.confidence == "low"
    assert result.set_aside == [SATELLITE]
    assert any("may be luck" in reason for reason in result.reasons)


def test_reworded_titles_with_the_same_text_are_copies():
    text = "A fire that started at midnight destroyed more than sixty stalls before crews arrived"
    a = report("6", "Paper A", "news", "Fire destroys Gulu stalls", summary=text)
    b = report("7", "Paper B", "news", "Traders weep as blaze wrecks market",
               summary=text + ", police said on Friday")
    assert looks_copied(a, b)
    assert not looks_copied(a, OTHER)


def test_two_stories_from_one_agency_are_one_source():
    a = report("8", "Paper A", "news", "Market burns", summary="GULU (Reuters) - A market burned")
    b = report("9", "Paper B", "news", "Traders lose goods", summary="Reporting by Reuters staff")
    assert looks_copied(a, b)


def test_a_paper_is_recognised_through_a_republisher():
    a = report("10", "Nile Post", "news", "x")
    assert same_publisher(a, report("11", "NilePost", "news", "y"))
    assert same_publisher(report("12", "The Independent (Kampala)", "news", "x"),
                          report("13", "The Independent", "news", "y"))
    assert not same_publisher(a, NEWS)


@pytest.mark.parametrize("trust, expected",
                         [("reported", "low"), ("measured", "medium"), ("reviewed", "high")])
def test_official_measurements_carry_weight(trust, expected):
    quake = report("14", "Survey", "sensor", "M 5.1", kind="earthquake", trust=trust)
    assert confidence(quake) == expected


def test_events_fade():
    event = only_event(SATELLITE)
    assert not assess(event, START + timedelta(hours=23)).is_old
    assert assess(event, START + timedelta(hours=25)).is_old


def test_far_apart_reports_stay_separate():
    kampala = report("15", "Paper C", "news", "Fire in Kampala", latitude=0.35, longitude=32.58)
    assert len(group_reports([SATELLITE, kampala])) == 2


def test_satellite_matches_must_be_close():
    """About 15 km away: near enough for two papers, not for a satellite."""
    assert len(group_reports([SATELLITE, report("16", "Paper A", "news", "Fire", latitude=2.905)])) == 2
    assert len(group_reports([NEWS, report("17", "Radio C", "news", "Fire", 60, latitude=2.905)])) == 1


def test_a_report_joins_the_nearest_event():
    near = report("18", "NASA satellite", "satellite", "Heat", 1, latitude=2.70)
    news = report("19", "Paper A", "news", "Fire", 30, latitude=2.71)
    events = group_reports([SATELLITE, near, news])
    assert [r.id for r in next(e for e in events if e.reports[0].id == "18").reports] == ["18", "19"]


def test_reports_on_both_sides_of_the_equator_can_match():
    assert len(group_reports([report("20", "A", "news", "Heat", latitude=0.05),
                              report("21", "B", "news", "Fire", latitude=-0.05)])) == 1


def explained(*reports):
    event = only_event(*reports)
    return other_explanations(event, assess(event, SOON))


def test_other_explanations_match_the_evidence():
    assert "A farmer clearing a field" in explained(SATELLITE)
    assert "An old story published again" in explained(NEWS)
    assert explained(SATELLITE, NEWS) == []


def test_not_found_is_different_from_not_looked_for():
    event = only_event(SATELLITE)
    assert missing_evidence(event, {"satellite", "news"}) == ["No news reports found"]
    assert "does not collect them yet" in missing_evidence(event, {"satellite"})[0]


def test_heavy_rain_supports_a_landslide_but_never_creates_one():
    rain = report("22", "Model", "weather", "Very heavy rain", 300, kind="flood")
    slide = report("23", "Paper A", "news", "Mudslide kills six", kind="landslide")
    assert [event.kind for event in group_reports([rain])] == ["flood"]

    events = {event.kind: event for event in group_reports([rain, slide])}
    assert events["landslide"].reports == [slide, rain]
    assert assess(events["landslide"], SOON).confidence == "medium"
    # Later rain is a clue, not a new sighting of the landslide.
    assert events["landslide"].last_seen == slide.observed_at
    assert events["flood"].reports == [rain]
