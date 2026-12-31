import json
import sqlite3
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import main
from collectors import earthquakes, news, weather
from collectors.base import Collector
from core.models import Event, Report
from core.places import Place
from core.store import Store
from tools import review_news

NOW = datetime(2027, 1, 2, 12, 0, tzinfo=timezone.utc)
HEADLINES = json.loads((Path(__file__).parent / "headlines.json").read_text())


@pytest.fixture
def store(tmp_path):
    return Store(tmp_path / "test.db")


# Earthquakes

def feature(id, longitude, latitude, status="automatic"):
    return {"id": id, "geometry": {"coordinates": [longitude, latitude, 10]},
            "properties": {"title": "M 4.5", "time": 1798700400000, "status": status,
                           "url": "https://example.org"}}


def test_earthquakes_keep_the_region_and_the_review_status():
    reports = earthquakes.parse({"features": [
        feature("a", 30.0, 0.5), feature("b", 140.0, 35.0),
        feature("c", 30.0, -0.5, "reviewed"), feature("d", 30.0, 1.0, "deleted")]})
    assert [(r.id, r.trust) for r in reports] == [("usgs:a", "measured"), ("usgs:c", "reviewed")]


def test_an_empty_world_is_a_failure():
    with pytest.raises(ValueError):
        earthquakes.parse({"features": []})


# News

@pytest.mark.parametrize("example", HEADLINES, ids=lambda e: e["title"][:40])
def test_headlines_are_understood(example):
    assert news.kind_of(example["title"]) == example["kind"]


def feed_xml(*items):
    body = "".join(
        f"<item><title><![CDATA[{title}]]></title><link>https://example.org/{i}</link>"
        f"<pubDate>{date}</pubDate><description><![CDATA[{text}]]></description></item>"
        for i, (title, date, text) in enumerate(items))
    return f'<?xml version="1.0"?><rss version="2.0"><channel>{body}</channel></rss>'.encode()


ALL_AFRICA = news.Feed("AllAfrica", "https://example.org/feed", "Uganda")
TODAY = "Sat, 02 Jan 2027 09:00:00 GMT"


def test_republished_stories_are_credited_to_the_original_paper():
    xml = feed_xml(("Uganda: Fire Guts Shops in Gulu", TODAY, "[Nile Post] Traders &amp; <b>owners</b> wept"))
    [report], unplaced, recent = news.parse(xml, ALL_AFRICA, NOW)
    assert (report.source, report.title) == ("Nile Post", "Fire Guts Shops in Gulu")
    assert report.summary == "Traders & owners wept"
    assert (round(report.latitude), round(report.longitude)) == (3, 32)
    assert (unplaced, recent) == (0, 1)


def test_old_unplaced_and_undated_stories_stay_off_the_map():
    xml = feed_xml(
        ("Fire in Gulu", "Mon, 21 Dec 2026 09:00:00 GMT", ""),
        ("Fire destroys warehouse", TODAY, "No town is named here"),
        ("Fire in Lira City", "not a date", ""))
    assert news.parse(xml, ALL_AFRICA, NOW) == ([], 1, 1)


def test_a_web_page_is_not_a_news_feed():
    with pytest.raises(Exception):
        news.parse(b"<html><body>Please log in</body></html>", ALL_AFRICA, NOW)


def test_one_broken_feed_is_noted_and_the_rest_still_work(monkeypatch):
    now = datetime.now(timezone.utc)
    xml = feed_xml(("Fire guts shops in Gulu", now.strftime("%a, %d %b %Y %H:%M:%S GMT"), ""))

    class Answer:
        content = xml

    def fake_download(url, **_):
        if "nilepost" in url:
            raise ConnectionError("down")
        return Answer()

    monkeypatch.setattr(news, "download", fake_download)
    collector = news.NewsCollector()
    assert collector.fetch()
    assert "1 of" in collector.note and "Nile Post" in collector.note

    monkeypatch.setattr(news, "download", lambda url, **_: 1 / 0)
    with pytest.raises(ConnectionError):
        collector.fetch()


def test_a_feed_without_stories_is_a_failure():
    with pytest.raises(ValueError):
        news.parse(feed_xml(), ALL_AFRICA, NOW)


def test_feeds_with_only_old_stories_are_a_failure(monkeypatch):
    class Answer:
        content = feed_xml(("Fire in Gulu", "Mon, 01 Jan 2024 09:00:00 GMT", ""))

    monkeypatch.setattr(news, "download", lambda url, **_: Answer())
    with pytest.raises(ConnectionError, match="no story is from the last 2 days"):
        news.NewsCollector().fetch()


# Weather

GULU = Place("Gulu", "Uganda", 2.77, 32.30, 100_000)
KASESE = Place("Kasese", "Uganda", 0.18, 30.08, 100_000)


def hours(rain=0.0, gust=20.0):
    times = [NOW - timedelta(hours=36) + timedelta(hours=h) for h in range(48)]
    return {"hourly": {"time": [t.strftime("%Y-%m-%dT%H:%M") for t in times],
                       "precipitation": [rain] * 47 + [None],
                       "wind_gusts_10m": [gust] * 47 + [None]}}


def test_only_the_last_24_hours_of_heavy_rain_count():
    [report], extremes = weather.parse([hours(rain=3), hours(rain=1)], [GULU, KASESE], NOW)
    assert "Wettest: Gulu, 72 mm" in extremes
    assert "Gulu" in report.title and "72 mm" in report.title
    assert report.kind == "flood" and report.source_type == "weather"


def test_strong_wind_is_a_storm():
    [report], extremes = weather.parse([hours(), hours(gust=88)], [GULU, KASESE], NOW)
    assert (report.kind, "88 km/h" in report.title) == ("storm", True)
    assert "Windiest: Kasese, 88 km/h" in extremes


def test_missing_weather_is_a_failure():
    with pytest.raises(ValueError):
        weather.parse([hours()], [GULU, KASESE], NOW)
    unknown = hours()
    unknown["hourly"]["wind_gusts_10m"] = [None] * 48
    with pytest.raises(ValueError, match="wind_gusts_10m"):
        weather.parse([unknown], [GULU], NOW)


def test_towns_to_watch_include_the_known_dangers():
    towns = {town.name for town in weather.choose_towns()}
    assert len(towns) <= weather.MAX_TOWNS
    assert {"Bududa", "Kasese", "Kampala", "Nairobi"} <= towns


# The news review tool

def test_the_review_explains_each_headline(monkeypatch, capsys):
    now = datetime.now(timezone.utc).strftime("%a, %d %b %Y %H:%M:%S GMT")

    class Answer:
        content = feed_xml(("Fire guts shops in Gulu", now, ""), ("Fire destroys store", now, ""),
                           ("Minister under fire", now, ""), ("Budget passed", now, ""))

    monkeypatch.setattr(review_news, "FEEDS", [ALL_AFRICA])
    monkeypatch.setattr(review_news, "download", lambda url: Answer())
    review_news.main()
    printed = capsys.readouterr().out
    assert "USED         fire, Gulu, Uganda" in printed
    assert "NO PLACE\n    Fire destroys store" in printed
    assert "TURNED DOWN\n    Minister under fire" in printed
    assert "Budget" not in printed


# Storage, failure and the server

class Unreliable(Collector):
    name = "unreliable"
    source_type = "sensor"
    working = True

    def fetch(self):
        if not self.working:
            raise ConnectionError("source is down")
        now = datetime.now(timezone.utc)
        return [Report("a", "Survey", "sensor", "earthquake", "M 4.5", 2.77, 32.30, now,
                       trust="measured")]


def test_a_failure_keeps_old_data_and_admits_it(store):
    collector = Unreliable()
    assert collector.status() == "loading"
    collector.refresh(store)
    assert collector.status() == "fresh"

    collector.working = False
    collector.refresh(store)
    assert "source is down" in collector.last_error
    assert len(store.since(datetime(2020, 1, 1, tzinfo=timezone.utc))) == 1
    assert collector.status(collector.last_success + timedelta(hours=2)) == "stale"


def test_a_source_that_never_worked_has_no_data(store):
    collector = Unreliable()
    collector.working = False
    collector.refresh(store)
    assert collector.status() == "no data"


def test_reports_survive_a_restart_and_are_forgotten_after_a_week(store):
    old = Report("old", "A", "news", "fire", "x", 1, 30, NOW - timedelta(days=8))
    new = Report("new", "A", "news", "fire", "x", 1, 30, NOW, summary="text")
    store.save("news", [old, new], NOW)
    reopened = Store(store.path)
    assert reopened.since(NOW - timedelta(days=30)) == [new]
    assert reopened.last_success("news") == NOW


def test_an_older_database_still_opens(tmp_path):
    path = tmp_path / "old.db"
    with sqlite3.connect(path) as db:
        db.execute("""CREATE TABLE reports (id TEXT PRIMARY KEY, source TEXT, source_type TEXT,
            kind TEXT, title TEXT, latitude REAL, longitude REAL, observed_at TEXT, url TEXT,
            summary TEXT, trust TEXT)""")
        db.execute("INSERT INTO reports VALUES ('a','A','news','fire','x',1,30,?,'','','reported')",
                   (NOW.isoformat(),))
    [report] = Store(path).since(NOW - timedelta(days=1))
    assert (report.id, report.topic, report.country) == ("a", "", "")


def test_a_source_can_correct_its_own_report(store):
    first = Report("q", "Survey", "sensor", "earthquake", "M 4.5", 1, 30, NOW, trust="measured")
    fixed = Report("q", "Survey", "sensor", "earthquake", "M 4.7", 1, 30, NOW, trust="reviewed")
    store.save("earthquakes", [first], NOW)
    store.save("earthquakes", [fixed], NOW)
    assert store.since(NOW - timedelta(days=1)) == [fixed]


def test_the_server_explains_an_event(store, monkeypatch):
    collector = Unreliable()
    collector.refresh(store)
    monkeypatch.setattr(main, "store", store)
    monkeypatch.setattr(main, "collectors", [collector])
    monkeypatch.setattr(main, "_cache", {"key": None, "events": []})
    body = TestClient(main.app).get("/api/events").json()
    [event] = body["events"]
    assert event["place"] == "Gulu, Uganda"
    assert event["confidence"] == "medium"
    assert event["other_explanations"] == ["An explosion at a mine or quarry"]
    assert event["missing"] == ["No news reports, because proofmap does not collect them yet"]
    assert body["sources"][0]["status"] == "fresh"


def test_common_heat_is_counted_around_a_news_story(store, monkeypatch):
    now = datetime.now(timezone.utc) - timedelta(minutes=5)
    heat = [Report(f"h{i}", "NASA satellite", "satellite", "fire", "Heat",
                   2.77 + 0.1 * (i // 5 - 2), 32.30 + 0.1 * (i % 5 - 2), now) for i in range(25)]
    story = Report("n", "Nile Post", "news", "fire", "Fire guts shops in Gulu", 2.77, 32.30, now)
    store.save("fires", [*heat, story], now)
    monkeypatch.setattr(main, "store", store)
    monkeypatch.setattr(main, "_cache", {"key": None, "events": []})
    events = TestClient(main.app).get("/api/events").json()["events"]
    event = next(e for e in events if any(r["id"] == "n" for r in e["independent_reports"]))
    assert event["confidence"] == "low"
    assert len(event["set_aside"]) == 1


def test_two_satellites_seeing_one_spot_count_it_once():
    at = NOW
    def heat(id, longitude):
        return Report(id, "NASA satellite", "satellite", "fire", "Heat", 2.77, longitude, at)
    story = Report("n", "Nile Post", "news", "fire", "Fire in Gulu", 2.77, 32.30, at)
    match, elsewhere, again = heat("a", 32.301), heat("b", 32.501), heat("c", 32.502)
    event = Event("fire", [match, story])
    assert main.other_heat_near(event, [match, story, elsewhere, again]) == 1


def test_a_landslide_is_shown_where_it_happened_not_where_it_rained(store, monkeypatch):
    now = datetime.now(timezone.utc) - timedelta(minutes=5)
    rain = Report("r", "Model", "weather", "flood", "Very heavy rain at Mbale", 1.08, 34.18,
                  now - timedelta(hours=6))
    slide = Report("s", "Nile Post", "news", "landslide", "Mudslide in Bududa", 1.01, 34.33, now)
    store.save("weather", [rain, slide], now)
    monkeypatch.setattr(main, "store", store)
    monkeypatch.setattr(main, "_cache", {"key": None, "events": []})
    events = TestClient(main.app).get("/api/events").json()["events"]
    event = next(e for e in events if e["kind"] == "landslide")
    assert (event["latitude"], event["confidence"]) == (1.01, "medium")
