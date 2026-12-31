from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient

from api import main
from collectors import fires, health
from collectors.news import Story, judge
from core.confidence import assess
from core.diseases import outbreak_in
from core.grouping import group_reports
from core.store import Store

NOW = datetime(2027, 1, 2, 12, 0, tzinfo=timezone.utc)


# Headlines

@pytest.mark.parametrize("title, expected", [
    ("Cholera outbreak kills four in Kasese", ("cholera", "")),
    ("Ten measles cases confirmed in Kayunga", ("measles", "")),
    ("Health ministry confirms Marburg death", ("Marburg", "")),
    ("Bubonic plague detected in Arua", ("plague", "")),
    ("Country declares Ebola outbreak over", ("Ebola", "over")),
    ("Ebola Outbreak Over, Says Health Ministry", ("Ebola", "over")),
    ("Agency congratulates Kenya on ending Ebola", ("Ebola", "over")),
    ("Rwanda now Marburg-free, says minister", ("Marburg", "over")),
    ("Uganda on high alert over Ebola outbreak in neighbouring state", None),
    ("Kenya wants Ebola travel restrictions lifted", None),
    ("Tests rule out Ebola in Mbarara patient", None),
    ("Cholera vaccination campaign reaches a million", None),
    ("Minister denies cholera deaths", None),
    ("Anthrax claims two lives in Kween", ("anthrax", "")),
    ("Schools closed as measles sweeps through Karamoja", ("measles", "")),
    ("Cattle quarantine lifted after Rift Valley fever", None),
    ("Corruption is a plague, says bishop", None),
    ("Scientists study how measles spreads", None),
    ("Heavy traffic hits Kampala", None),
])
def test_outbreak_headlines(title, expected):
    assert outbreak_in(title) == expected


def story(title, summary="", country="Uganda", days_ago=1, publisher="Nile Post"):
    return Story(title, summary, f"https://example.org/{abs(hash((title, publisher)))}", publisher,
                 country, NOW - timedelta(days=days_ago))


@pytest.mark.parametrize("title, summary, home, country", [
    ("Cholera kills four in Kasese", "", None, "Uganda"),
    ("Kenya declares Ebola outbreak over as Congo's epidemic continues", "", "Kenya", "Kenya"),
    # The virus is named after Bundibugyo, but this is not about that town.
    ("Ebola Bundibugyo virus kills ten in DR Congo", "", "Uganda", "Democratic Republic of the Congo"),
    ("Sudan virus disease confirmed in patient", "", "Uganda", "Uganda"),
    ("Crimean-Congo fever case confirmed in Mubende", "", "Uganda", "Uganda"),
])
def test_the_right_country_is_chosen(title, summary, home, country):
    result, report = judge(story(title, summary, home), NOW)
    assert (result, report.country) == ("used", country)
    assert report.latitude is None  # never a dot on the map


def test_two_countries_are_not_guessed_between():
    assert judge(story("Cholera spreads in Kenya and Tanzania"), NOW) == ("no place", None)


def test_an_older_ending_is_still_read_but_an_older_fire_is_not():
    assert judge(story("Uganda declares Ebola outbreak over", days_ago=9), NOW)[0] == "used"
    assert judge(story("Fire guts shops in Gulu", days_ago=9), NOW)[0] == "turned down"


# Official notices

def notice(title, days_ago, id="2026-DON1"):
    date = (NOW - timedelta(days=days_ago)).strftime("%Y-%m-%dT%H:%M:%SZ")
    return {"Title": title, "PublicationDate": date, "ItemDefaultUrl": f"/{id}"}


def official(*notices):
    return health.parse({"value": list(notices)}, NOW)[0]


def test_notices_are_read_and_other_regions_are_left_out():
    reports = official(
        notice("Ebola disease caused by Bundibugyo virus- Democratic Republic of the Congo", 20),
        notice("Influenza A(H5N1) - United States of America", 30),
        notice("Cholera - Global", 31),
        notice("Marburg virus disease \u2013 Ethiopia", 32),
        notice("Mpox - Republic of the Congo", 33),
        notice("Yearly activities \u2013 2025", 34))
    assert [(r.topic, r.country) for r in reports] == [
        ("Ebola", "Democratic Republic of the Congo"), ("Marburg", "Ethiopia")]
    assert reports[0].url.endswith("/item/2026-DON1")


def test_an_empty_or_abandoned_list_is_a_failure():
    with pytest.raises(ValueError):
        health.parse({"value": []}, NOW)
    with pytest.raises(ValueError):
        official(notice("Cholera - Kenya", 200))


# Confidence

def outbreak(*reports):
    [event] = group_reports(list(reports))
    return event, assess(event, NOW)


def news_report(title, **options):
    return judge(story(title, **options), NOW)[1]


def test_news_alone_never_confirms_an_outbreak():
    papers = [news_report(title, publisher=name) for title, name in [
        ("Cholera kills four in Kasese", "Paper A"),
        ("Hospital confirms cholera as patients arrive", "Paper B"),
        ("Cholera toll rises in western district", "Paper C"),
        ("Cholera cases overwhelm clinics", "Paper D")]]
    _, result = outbreak(*papers)
    assert len(result.independent_reports) == 4 and result.confidence == "low"
    assert any("Not confirmed by a health authority" in reason for reason in result.reasons)


def test_a_health_authority_confirms_it():
    _, result = outbreak(*official(notice("Cholera - Uganda", 5)))
    assert result.confidence == "high" and not result.is_old
    assert any("28 December 2026" in reason for reason in result.reasons)


def test_an_ending_is_believed_until_newer_reports():
    [confirmed] = official(notice("Ebola disease - Uganda", 30))
    ending = news_report("Uganda declares Ebola outbreak over", days_ago=9)
    event, result = outbreak(confirmed, ending)
    assert event.is_over and result.is_old
    assert any("Reported over by Nile Post" in reason for reason in result.reasons)

    event, _ = outbreak(confirmed, ending, news_report("New Ebola case confirmed in Mubende"))
    assert not event.is_over


# Volcanoes

def test_heat_at_a_volcano_is_not_called_a_fire():
    header = "latitude,longitude,acq_date,acq_time,confidence,frp\n"
    rows = "".join(f"{lat},{lon},2027-01-02,{time},nominal,20\n" for lat, lon, time in [
        (-1.41, 29.20, "0010"), (-1.36, 29.20, "1140"), (-1.52, 29.25, "0010"), (2.77, 32.30, "0010")])
    reports, _ = fires.parse(header + rows, "NOAA-20")
    events = group_reports(reports)
    assert sorted((e.kind, e.reports[0].topic, len(e.reports)) for e in events) == [
        ("fire", "", 1), ("volcano", "Nyamulagira", 2), ("volcano", "Nyiragongo", 1)]


def test_news_of_an_eruption_joins_the_volcano():
    report = judge(story("Nyiragongo volcano erupts near Goma"), NOW)[1]
    assert (report.kind, report.topic, report.latitude) == ("volcano", "Nyiragongo", -1.52)


# The server

def test_outbreaks_reach_the_page_without_a_position(tmp_path, monkeypatch):
    now = datetime.now(timezone.utc)
    store = Store(tmp_path / "test.db")
    date = (now - timedelta(days=20)).strftime("%Y-%m-%dT%H:%M:%SZ")
    reports, _ = health.parse({"value": [{"Title": "Cholera - Kenya", "PublicationDate": date}]}, now)
    store.save("health", reports, now)
    monkeypatch.setattr(main, "store", store)
    monkeypatch.setattr(main, "_cache", {"key": None, "events": []})
    [event] = TestClient(main.app).get("/api/events").json()["events"]
    assert (event["place"], event["latitude"], event["topic"]) == ("Kenya", None, "cholera")
    assert (event["confidence"], event["is_over"]) == ("high", False)
