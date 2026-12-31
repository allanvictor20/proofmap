from datetime import datetime, timezone

import pytest

from collectors import fires

HEADER = ("latitude,longitude,bright_ti4,scan,track,acq_date,acq_time,satellite,"
          "instrument,confidence,version,bright_ti5,frp,daynight\n")


def parse(text):
    return fires.parse(text, "NOAA-20")[0]


def row(latitude, longitude, time="1032", confidence="nominal", frp=5.0):
    return (f"{latitude},{longitude},330.1,0.4,0.4,2027-01-01,{time},N,VIIRS,"
            f"{confidence},2.0NRT,290.2,{frp},D\n")


def test_neighbouring_detections_become_one_report_at_the_strongest_point():
    text = HEADER + row(2.771, 32.301, frp=4) + row(2.774, 32.304, frp=9.5)
    [report] = parse(text)
    assert (report.latitude, report.longitude) == (2.774, 32.304)
    assert "2 detections" in report.title and "9.5 megawatts" in report.title


def test_weak_detections_and_other_regions_are_left_out():
    text = (HEADER + row(2.77, 32.30, confidence="low") + row(2.77, 32.30, confidence="l")
            + row(-33.9, 18.4) + row(2.77, 32.30, confidence="h"))
    assert len(parse(text)) == 1


def test_times_after_midnight_are_read_correctly():
    [report] = parse(HEADER + row(2.77, 32.30, time="5"))
    assert report.observed_at == datetime(2027, 1, 1, 0, 5, tzinfo=timezone.utc)


def test_squares_are_not_joined_across_the_equator():
    assert len(parse(HEADER + row(0.01, 32.30) + row(-0.01, 32.30))) == 2


def test_an_error_page_and_an_empty_file_are_both_failures():
    """An empty file once looked like "no fires", after a satellite was retired."""
    with pytest.raises(ValueError):
        parse("<html>Service unavailable</html>")
    with pytest.raises(ValueError, match="no detections anywhere"):
        parse(HEADER)


def test_no_fires_here_is_fine_if_there_are_some_elsewhere():
    assert fires.parse(HEADER + row(-33.9, 18.4), "NOAA-20") == ([], 1)


def test_one_lost_satellite_is_noted_and_two_are_a_failure(monkeypatch):
    class Answer:
        def __init__(self, text):
            self.text = text

    good = HEADER + row(2.77, 32.30)
    monkeypatch.setattr(fires, "download", lambda url, **_: Answer(good if "J1_" in url else HEADER))
    collector = fires.FireCollector()
    assert len(collector.fetch()) == 1
    assert "1 from NOAA-20" in collector.looked_at and "NOAA-21" in collector.note

    monkeypatch.setattr(fires, "download", lambda url, **_: Answer(HEADER))
    with pytest.raises(ConnectionError):
        collector.fetch()


def test_a_damaged_row_does_not_lose_the_others():
    assert len(parse(HEADER + "2.77,32.30\n" + row(2.77, 32.30))) == 1
