from datetime import datetime, timedelta, timezone

from core.confidence import assess
from core.explanations import missing_evidence, other_explanations
from core.grouping import group_reports
from core.models import Report

START = datetime(2027, 1, 1, 10, 0, tzinfo=timezone.utc)


def report(id, source, source_type, title, minutes=0, latitude=2.77, longitude=32.30):
    return Report(id, source, source_type, "fire", title, latitude, longitude,
                  START + timedelta(minutes=minutes))


SATELLITE = report("1", "satellite", "satellite", "Strong heat detected")
NEWS = report("2", "paper-a", "news", "Fire destroys stalls at Gulu main market", 40)
COPY = report("3", "paper-b", "news", "Fire destroys stalls at Gulu main market today", 75)


def test_the_gulu_story():
    """Low with one source, medium with two, and no higher for a copy."""
    def confidence(reports):
        [event] = group_reports(reports)
        return assess(event, START + timedelta(hours=2)).confidence

    assert confidence([SATELLITE]) == "low"
    assert confidence([SATELLITE, NEWS]) == "medium"
    assert confidence([SATELLITE, NEWS, COPY]) == "medium"


def test_a_separately_written_story_raises_confidence():
    other = report("4", "radio", "news", "Traders count losses after overnight blaze", 90)
    [event] = group_reports([SATELLITE, NEWS, other])
    assert assess(event, START + timedelta(hours=2)).confidence == "high"


def test_one_source_repeating_itself_is_not_new_evidence():
    again = report("5", "satellite", "satellite", "Strong heat detected", 30)
    [event] = group_reports([SATELLITE, again])
    assert assess(event, START).confidence == "low"


def test_events_fade():
    [event] = group_reports([SATELLITE])
    assert not assess(event, START + timedelta(hours=23)).is_old
    assert assess(event, START + timedelta(hours=25)).is_old


def test_far_apart_reports_stay_separate():
    kampala = report("6", "paper-c", "news", "Fire in Kampala", latitude=0.35, longitude=32.58)
    assert len(group_reports([SATELLITE, kampala])) == 2


def test_reports_on_both_sides_of_the_equator_can_match():
    north = report("7", "satellite", "satellite", "Heat", latitude=0.05)
    south = report("8", "paper-a", "news", "Fire", latitude=-0.05)
    assert len(group_reports([north, south])) == 1


def test_other_explanations_go_once_news_agrees():
    [heat_only] = group_reports([SATELLITE])
    [with_news] = group_reports([SATELLITE, NEWS])
    assert "A farmer clearing a field" in other_explanations(heat_only)
    assert other_explanations(with_news) == []


def test_not_found_is_different_from_not_looked_for():
    [event] = group_reports([SATELLITE])
    assert missing_evidence(event, {"satellite", "news"}) == ["No news reports found"]
    assert "does not collect them yet" in missing_evidence(event, {"satellite"})[0]
