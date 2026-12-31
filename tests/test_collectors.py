from datetime import timedelta

from fastapi.testclient import TestClient

from api import main
from collectors.base import Collector
from collectors.earthquakes import parse


def feature(id, longitude, latitude):
    return {"id": id, "geometry": {"coordinates": [longitude, latitude, 10]},
            "properties": {"title": "M 4.5", "time": 1798700400000, "url": "https://example.org"}}


def test_only_east_african_earthquakes_are_kept():
    reports = parse({"features": [feature("a", 30.0, 0.5), feature("b", 140.0, 35.0)]})
    assert [r.id for r in reports] == ["usgs:a"]
    assert (reports[0].latitude, reports[0].longitude) == (0.5, 30.0)


class Unreliable(Collector):
    name = "unreliable"
    source_type = "sensor"
    working = True

    def fetch(self):
        if not self.working:
            raise ConnectionError("source is down")
        return parse({"features": [feature("a", 30.0, 0.5)]})


def test_a_failure_keeps_old_data_and_admits_it():
    collector = Unreliable()
    assert collector.status() == "loading"
    collector.refresh()
    assert collector.status() == "fresh"

    collector.working = False
    assert len(collector.refresh()) == 1
    assert "source is down" in collector.last_error
    assert collector.status(collector.last_success + timedelta(hours=2)) == "stale"


def test_a_source_that_never_worked_has_no_data():
    collector = Unreliable()
    collector.working = False
    collector.refresh()
    assert collector.status() == "no data"


def test_the_server_returns_evidence_and_source_health(monkeypatch):
    collector = Unreliable()
    collector.refresh()
    monkeypatch.setattr(main, "collectors", [collector])
    body = TestClient(main.app).get("/events").json()
    assert body["events"][0]["confidence"] == "low"
    assert body["events"][0]["reasons"]
    assert (body["events"][0]["latitude"], body["events"][0]["longitude"]) == (0.5, 30.0)
    assert body["events"][0]["other_explanations"] == ["An explosion at a mine or quarry"]
    assert body["sources"][0]["status"] == "fresh"
