"""Checks on the layers, with made-up answers in place of the real services."""

import io
import json
import zipfile
from datetime import datetime, timedelta, timezone
from math import cos, hypot, radians

import pytest

import layers.base as base
from collectors.region import EAST, NORTH, SOUTH, WEST
from layers import aircraft, conflict, figures, headlines, internet, lookup, satellites, ships, surroundings
from layers.base import Layer, make_item, safe_link, saved_json
from layers.catalogue import build_layers
from layers.countries import COUNTRIES

UTC = timezone.utc
NOW = datetime(2026, 12, 31, 12, tzinfo=UTC)
KENYA = next(c for c in COUNTRIES if c.name == "Kenya")


class Answer:
    def __init__(self, value=None, text="", content=b""):
        self.value, self.text, self.content = value, text, content

    def json(self):
        return self.value


@pytest.fixture(autouse=True)
def own_cache(tmp_path, monkeypatch):
    monkeypatch.setattr(base, "CACHE", tmp_path)


class Counter(Layer):
    name = title = group = source = "test"

    def __init__(self, fail=False):
        super().__init__()
        self.calls, self.fail = 0, fail

    def fetch(self):
        self.calls += 1
        if self.fail:
            raise ConnectionError("down")
        return [make_item("a", "A", 0, 32)]


# --- What every layer shares


def test_a_layer_downloads_only_when_due():
    layer = Counter()
    assert layer.status() == "loading"
    layer.refresh_if_due(wait=True)
    layer.refresh_if_due(wait=True)
    assert layer.calls == 1 and layer.status() == "fresh" and len(layer.current()) == 1


def test_a_failure_keeps_old_items_and_waits_longer_each_time():
    layer = Counter()
    layer.refresh()
    layer.fail = True
    waits = []
    for _ in range(3):
        layer.refresh()
        waits.append(layer._next - datetime.now(UTC))
    assert len(layer.current()) == 1 and "down" in layer.last_error
    assert waits[0] < waits[1] < waits[2]


def test_old_aircraft_are_dropped_rather_than_shown_as_current():
    layer = Counter()
    layer.drop_after = timedelta(minutes=10)
    layer.refresh()
    assert layer.current(datetime.now(UTC) + timedelta(minutes=11)) == []


def test_a_layer_without_its_key_says_so_and_never_downloads(monkeypatch):
    monkeypatch.delenv("TEST_KEY", raising=False)
    layer = Counter()
    layer.key = "TEST_KEY"
    layer.refresh_if_due(wait=True)
    assert layer.status() == "needs key" and layer.calls == 0
    monkeypatch.setenv("TEST_KEY", "x")
    layer.refresh_if_due(wait=True)
    assert layer.calls == 1


def test_keys_are_read_from_a_file(tmp_path, monkeypatch):
    monkeypatch.delenv("A_KEY", raising=False)
    monkeypatch.setenv("B_KEY", "real")
    file = tmp_path / ".env"
    file.write_text("# note\nA_KEY = 'abc=='\nB_KEY=file\nEMPTY=\n", encoding="utf-8")
    base.load_keys(file)
    import os
    assert os.environ["A_KEY"] == "abc==" and os.environ["B_KEY"] == "real" and "EMPTY" not in os.environ


@pytest.mark.parametrize("url,kept", [("https://a.ug/x", True), ("javascript:alert(1)", False), ("", False),
                                      (None, False), ("data:text/html,x", False), ("http://a b", False)])
def test_only_web_links_are_kept(url, kept):
    assert bool(safe_link(url)) == kept


def test_an_old_saved_file_beats_nothing():
    saved_json("x", timedelta(0), lambda: [1])

    def fail():
        raise ConnectionError
    assert saved_json("x", timedelta(0), fail) == [1]
    with pytest.raises(ConnectionError):
        saved_json("never saved", timedelta(0), fail)


def test_every_layer_has_what_the_page_needs():
    layers = build_layers()
    assert len(layers) >= 30
    for name, layer in layers.items():
        about = layer.describe()
        assert about["name"] == name and about["title"] and about["group"] and about["source"]
        assert not layer.key or layer.key_url.startswith("https://")


def test_saved_sites_are_in_the_region_and_have_different_names():
    for layer in build_layers().values():
        if isinstance(layer, base.SavedLayer):
            ids = [item["id"] for item in layer.items]
            assert ids and len(ids) == len(set(ids)), layer.name
            assert all(SOUTH <= i["latitude"] <= NORTH and WEST <= i["longitude"] <= EAST for i in layer.items)


# --- Aircraft


def plane(**fields):
    return {"hex": "04c044", "lat": -1.2, "lon": 36.4, "alt_baro": 18000, "gs": 438, "track": 285, **fields}


@pytest.mark.parametrize("fields,kind", [
    (dict(flight="KQA508  ", r="5Y-KYE", t="B738"), "airline"),
    (dict(flight="5YKYE", r="5Y-KYE", t="C208"), "private"),
    (dict(flight="KQA508", squawk="7700"), "emergency"),
    (dict(flight="KQA508", squawk="1200", emergency="none"), "airline"),
    (dict(flight="RCH123", t="C17", dbFlags=1), "military"),
    (dict(flight="FORTE11", t="Q4", dbFlags=1), "drone"),
    (dict(r="5X-ABC", t="EC30", category="A7"), "helicopter"),
])
def test_kinds_of_aircraft(fields, kind):
    assert aircraft.classify(plane(**fields))[0] == kind


def test_an_aircraft_is_described_in_everyday_units():
    item = aircraft.to_item(plane(flight="KQA508", desc="BOEING 737-800", seen_pos=30), "adsb.lol", NOW)
    assert item["details"]["Height"] == "5,490 m" and item["details"]["Speed"] == "811 km/h"
    assert item["details"]["Registered in"] == "Kenya" and item["seen_at"] == NOW - timedelta(seconds=30)
    assert aircraft.to_item(plane(lat=51.5, lon=0.1), "adsb.lol", NOW) is None


def test_the_circles_cover_every_corner_of_the_region():
    points = aircraft.sweep_points()
    for lat10 in range(int(SOUTH * 10), int(NORTH * 10) + 1, 5):
        for lon10 in range(int(WEST * 10), int(EAST * 10) + 1, 5):
            lat, lon = lat10 / 10, lon10 / 10
            nearest = min(hypot(lat - a, (lon - o) * cos(radians((lat + a) / 2))) * 60 for a, o in points)
            assert nearest <= aircraft.RADIUS, (lat, lon)


def test_the_second_service_steps_in(monkeypatch):
    def download(url, **_):
        if "adsb.lol" in url:
            raise ConnectionError("down")
        return Answer({"aircraft": [plane()]})
    monkeypatch.setattr(aircraft, "download", download)
    assert [service for _, service in aircraft.Sky(pause=0).look()] == ["adsb.fi"]


def test_no_service_is_a_failure_and_not_an_empty_sky(monkeypatch):
    def download(url, **_):
        raise ConnectionError("down")
    monkeypatch.setattr(aircraft, "download", download)
    with pytest.raises(ConnectionError):
        aircraft.Sky(pause=0).look()


def test_jamming_squares_do_not_merge_across_the_equator():
    """ShadowBroker's version rounds towards zero, so it joins these into one square."""
    north = [plane(lat=0.5, lon=36.5, nac_p=3) for _ in range(2)]
    south = [plane(lat=-0.5, lon=36.5, nac_p=3) for _ in range(2)]
    assert aircraft.jammed_squares(north + south) == []
    assert aircraft.jammed_squares(south * 2) == [(-1, 36, 4, 4)]


def test_one_bad_instrument_is_not_jamming():
    assert aircraft.jammed_squares([plane(nac_p=3), plane(nac_p=9), plane(nac_p=10)]) == []


# --- Satellites


def test_a_satellite_that_never_moves_stays_over_one_point():
    """A television satellite at 36 degrees east, with the angles that put it there."""
    epoch = datetime(2026, 12, 31, tzinfo=UTC)
    days = (epoch - datetime(2000, 1, 1, 12, tzinfo=UTC)).total_seconds() / 86400
    turned = (280.46061837 + 360.98564736629 * days) % 360
    row = {"NORAD_CAT_ID": 99999, "EPOCH": "2026-12-31T00:00:00.000000", "MEAN_MOTION": 1.0027379, "BSTAR": 0,
           "ECCENTRICITY": 0.0001, "INCLINATION": 0.01, "RA_OF_ASC_NODE": 0, "ARG_OF_PERICENTER": 0,
           "MEAN_ANOMALY": (turned + 36) % 360}
    orbit = satellites.load_orbit(row)
    for hours in (0, 7, 20):
        latitude, longitude, height = satellites.position(orbit, epoch + timedelta(hours=hours))
        assert abs(latitude) < 0.2 and abs(longitude - 36) < 0.3 and 35_700 < height < 35_900


@pytest.mark.parametrize("name,purpose,country", [
    ("YAOGAN-35A", "spy", "China"), ("GSAT0101 (GALILEO-PFM)", "navigation", "EU"),
    ("ISS (ZARYA)", "space station", "Intl"), ("SWISSCUBE", "science", ""), ("MISSION 1", "science", "")])
def test_satellites_are_named_by_whole_words(name, purpose, country):
    """"ISS" is inside "MISSION" and "SWISSCUBE", which fools a plain search."""
    found = satellites.identify(name, "science")
    assert (found[0], found[2]) == (purpose, country)


# --- Fighting and protests


def gdelt_file(*rows):
    lines = []
    for row in rows:
        cells = [""] * 61
        defaults = {conflict.ADDED: "20261231100000", conflict.ROOT: "14", conflict.CODE: "141", conflict.COUNTRY: "UG",
                    conflict.PLACE_TYPE: "4", conflict.PLACE: "Kampala, Kampala, Uganda", conflict.LATITUDE: "0.3163",
                    conflict.LONGITUDE: "32.5822", conflict.ARTICLES: "3", conflict.LINK: "https://a.ug/1"}
        for column, value in {**defaults, **row}.items():
            cells[column] = value
        lines.append("\t".join(cells))
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w") as archive:
        archive.writestr("x.CSV", "\n".join(lines))
    return conflict.read_file(memory.getvalue())


def test_many_articles_about_one_protest_make_one_mark():
    file = gdelt_file({}, {conflict.LINK: "https://b.ug/2"}, {conflict.LINK: "https://b.ug/2"},
                      {conflict.COUNTRY: "FR"}, {conflict.ROOT: "19", conflict.CODE: "190"})
    [item] = conflict.merge({"20261231100000": file}, {"protests"}, NOW - timedelta(days=1))
    assert item["name"].startswith("Demonstration, ") and "Kampala" in item["name"]
    assert item["details"]["Articles"] == "2" and item["details"]["Websites"].startswith("2:")
    assert len(conflict.merge({"20261231100000": file}, {"conflict"}, NOW - timedelta(days=1))) == 1


def test_when_only_the_country_is_known_it_says_so():
    file = gdelt_file({conflict.PLACE_TYPE: "1", conflict.PLACE: "Uganda", conflict.LATITUDE: "1", conflict.LONGITUDE: "32"})
    [item] = conflict.merge({"20261231100000": file}, {"protests"}, NOW - timedelta(days=1))
    assert item["name"] == "Demonstration, Uganda" and "middle" in item["note"]


def test_each_news_file_is_downloaded_once(monkeypatch):
    asked = []
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, "w") as archive:
        archive.writestr("x", "")
    stamp = datetime.now(UTC).replace(minute=0, second=0).strftime("%Y%m%d%H%M%S")

    def download(url, **_):
        asked.append(url)
        return Answer(text=f"1 a http://data.gdeltproject.org/gdeltv2/{stamp}.export.CSV.zip", content=memory.getvalue())
    monkeypatch.setattr(conflict, "download", download)
    gdelt = conflict.Gdelt()
    assert len(gdelt.look()) == conflict.AT_ONCE
    gdelt.look()
    files = [url for url in asked if url.endswith(".zip")]
    assert len(files) == len(set(files)) == conflict.AT_ONCE * 2
    again = conflict.Gdelt()  # after a restart
    again.look()
    files = [url for url in asked if url.endswith(".zip")]
    assert len(files) == len(set(files)) == conflict.AT_ONCE * 3


# --- Internet


def alert(level, value, history, minutes_ago, kind="region", name="Nairobi", source="bgp"):
    return {"datasource": source, "entity": {"code": "2092", "name": name, "type": kind, "attrs": {}},
            "time": int((NOW - timedelta(minutes=minutes_ago)).timestamp()), "level": level, "value": value,
            "historyValue": history}


def test_an_internet_cut_is_placed_in_the_country_we_asked_about():
    [item] = internet.cuts_in([alert("critical", 40, 100, 60)], KENYA, NOW)
    assert item["subtype"] == "ongoing" and item["details"]["Biggest drop"] == "60%"
    assert abs(item["latitude"] + 1.28) < 0.2


def test_a_cut_that_ended_is_marked_as_over():
    [item] = internet.cuts_in([alert("normal", 100, 100, 5), alert("critical", 40, 100, 60)], KENYA, NOW)
    assert item["subtype"] == "over" and item["seen_at"] == NOW - timedelta(minutes=60)


def test_small_dips_are_not_cuts():
    assert internet.cuts_in([alert("warning", 95, 100, 60)], KENYA, NOW) == []


def test_only_public_addresses_are_listed():
    found = internet.read_c2intel("#ip,port,ioc\n41.210.1.1,443,Cobalt\n10.0.0.1,80,x\nbad,1,x\n")
    assert list(found) == ["41.210.1.1"]
    csv = "Family,URL,IP,FirstSeen\nX,http://a,41.210.1.2,20-12-2026\nX,http://a,41.210.1.3,20-12-2020\n"
    assert list(internet.read_viriback(csv, NOW)) == ["41.210.1.2"]


# --- Nature, radio, people


def test_disaster_alerts_for_our_countries_are_kept():
    def item(number, lat, lon, country):
        return (f"<item><title>Drought {number}</title><link>https://www.gdacs.org/r?{number}</link>"
                f"<pubDate>Mon, 28 Dec 2026 07:25:32 GMT</pubDate><geo:Point><geo:lat>{lat}</geo:lat>"
                f"<geo:long>{lon}</geo:long></geo:Point><gdacs:eventtype>DR</gdacs:eventtype><gdacs:alertlevel>Orange"
                f"</gdacs:alertlevel><gdacs:eventid>{number}</gdacs:eventid><gdacs:country>{country}</gdacs:country></item>")
    xml = ('<rss xmlns:gdacs="http://www.gdacs.org" xmlns:geo="http://www.w3.org/2003/01/geo/wgs84_pos#"><channel>'
           + item(1, 5, 45, "Somalia, Kenya") + item(2, -17, -177, "Fiji") + "</channel></rss>")
    items, looked = surroundings.read_gdacs(xml.encode())
    assert looked == 2 and [i["details"]["Kind"] for i in items] == ["drought"]
    assert items[0]["details"]["Alert level"] == "orange"


def test_the_receiver_list_is_read_though_it_is_not_quite_json():
    text = '// list\nvar kiwisdr_com =\n[\n{"name":"A // B","gps":"(-1.2, 36.8)",},\n];\n'
    assert surroundings.read_kiwi(text)[0]["name"] == "A // B"


def test_displaced_people_are_added_up(monkeypatch):
    rows = [{"coa_iso": "UGA", "coo_name": "South Sudan", "refugees": 900, "asylum_seekers": "50", "idps": "-"},
            {"coa_iso": "UGA", "coo_name": "Sudan", "refugees": "100", "asylum_seekers": 0, "idps": 0},
            {"coa_iso": "FRA", "coo_name": "Sudan", "refugees": 5, "asylum_seekers": 0, "idps": 0}]
    monkeypatch.setattr(surroundings, "download", lambda *a, **k: Answer({"items": rows}))
    [item] = surroundings.DisplacedLayer().fetch()
    assert item["name"] == "Uganda: 1,050 displaced people"
    assert item["details"]["Refugees mostly from"] == "South Sudan (900), Sudan (100)"


def test_a_ship_is_put_together_from_its_messages():
    layer = ships.ShipLayer()
    about = {"MMSI": 634123456, "ShipName": "MV PEMBA  "}
    layer.hear({"MessageType": "ShipStaticData", "MetaData": about,
                "Message": {"ShipStaticData": {"Type": 71, "Destination": "MOMBASA "}}}, NOW)
    layer.hear({"MessageType": "PositionReport", "MetaData": about, "Message": {"PositionReport": {
        "Latitude": -4.1, "Longitude": 39.8, "Sog": 10, "Cog": 90, "TrueHeading": 511}}}, NOW)
    item = layer.to_item(634123456, layer.ships[634123456])
    assert (item["name"], item["subtype"], item["heading"]) == ("MV PEMBA", "cargo", 90)
    assert item["details"]["Flag"] == "Kenya" and item["details"]["Going to"] == "MOMBASA"


# --- Headlines


def story(title, summary="", country=None, publisher="Nile Post"):
    return headlines.Story(title, summary, f"https://a.ug/{abs(hash(title))}", publisher, country, NOW)


def test_the_same_headline_from_two_feeds_is_shown_once():
    items = headlines.to_items([story("Police arrest five in Gulu"), story("Police arrest five in Gulu - Daily Monitor",
                                                                         publisher="Daily Monitor")], NOW)
    assert len(items) == 1 and items[0]["subtype"] == "security" and "Gulu" in items[0]["details"]["Place"]


def test_a_headline_without_a_town_goes_to_its_country():
    [item] = headlines.to_items([story("Shilling gains against the dollar", country="Uganda")], NOW)
    assert "middle" in item["note"] and item["subtype"] == "economy"


def test_telegram_posts_are_cleaned():
    page = ('<div data-post="chan/12"><div class="tgme_widget_message_text js-x" dir="auto">Clashes near <b>Goma</b>'
            '<br/>today</div><time datetime="2026-12-31T10:00:00+00:00"></time></div>')
    [item] = headlines.read_channel(page, "chan", NOW)
    assert item["name"] == "Clashes near Goma today" and item["url"] == "https://t.me/chan/12"


# --- The score


def test_the_score_rises_with_fighting():
    calm = figures.score({"all": 1000, "conflict": 100, "protests": 10, "crackdown": 30}, 3, 0)
    war = figures.score({"all": 1000, "conflict": 400, "protests": 80, "crackdown": 200}, 4, 100)
    assert calm["score"] == 26 and war["score"] == 96


def test_too_little_news_gives_no_score_rather_than_a_low_one():
    assert figures.score({"all": 50, "conflict": 0, "protests": 0, "crackdown": 0}, 2, 0)["score"] is None
    assert figures.score({"all": 900, "conflict": 0, "protests": 0, "crackdown": 0}, None, 0)["score"] is None


def test_travel_advice_does_not_mix_up_the_two_sudans_or_the_two_congos():
    xml = "".join(f"<item><title>{t}</title></item>" for t in (
        "South Sudan - Level 4: Do Not Travel", "Uganda - Level 3: Reconsider Travel",
        "Democratic Republic of the Congo - Level 4: Do Not Travel", "Republic of the Congo - Level 2: Caution"))
    assert figures.read_advice(f"<rss>{xml}</rss>".encode()) == {
        "South Sudan": 4, "Uganda": 3, "Democratic Republic of the Congo": 4}


# --- Lookups


@pytest.mark.parametrize("text", ["127.0.0.1", "192.168.1.1", "::1", "169.254.169.254", "ab", "??"])
def test_private_addresses_and_nonsense_are_refused(text):
    with pytest.raises(ValueError):
        lookup.look_up(text)


def test_a_website_lookup_survives_one_broken_registry(monkeypatch):
    def download(url, **_):
        if "rdap" in url:
            return Answer({"ldhName": "MAK.AC.UG", "events": [{"eventAction": "registration", "eventDate": "1995-01-01T0"}]})
        if "dns.google" in url:
            return Answer({"Answer": [{"data": "41.0.0.1"}]})
        raise ConnectionError
    monkeypatch.setattr(lookup, "download", download)
    answer = lookup.look_up("https://mak.ac.ug/page")
    assert answer["asked"] == "mak.ac.ug" and answer["found"]["Registered"] == "1995-01-01"
    assert answer["failed"] == ["certificates"]


def test_sanctions_need_every_word(monkeypatch):
    text = ("id,schema,name,aliases,countries,sanctions\n1,Organization,Example Gold Refinery,EGR;Golden,ug,SDN\n"
            "2,Person,Someone Else,,sd,SDN\n")
    monkeypatch.setattr(lookup, "download", lambda *a, **k: Answer(text=text))
    assert [m["name"] for m in lookup.look_up("gold example")["matches"]] == ["Example Gold Refinery"]
    assert lookup.look_up("gold nothing")["matches"] == []


# --- The server


def test_the_server_lists_and_shows_layers():
    from fastapi.testclient import TestClient

    from api.main import app
    client = TestClient(app)  # without "with", so nothing starts downloading
    names = [layer["name"] for layer in client.get("/api/layers").json()]
    assert "aircraft" in names and "power" in names
    answer = client.get("/api/layers/power").json()
    assert answer["status"] == "fresh" and len(answer["items"]) == answer["count"]
    assert client.get("/api/layers/nothing").status_code == 404
    assert client.get("/api/lookup", params={"q": "127.0.0.1"}).status_code == 400
    json.dumps(answer)


def test_what_stands_near_a_point():
    from api.main import near
    found = near(0.44, 33.18)  # Jinja, where the Nile leaves Lake Victoria
    assert any("power" == place["layer"] for place in found)
    assert [place["km"] for place in found] == sorted(place["km"] for place in found)


def test_wildfire_notices_are_left_out_because_we_have_the_fires():
    def item(kind, lat, lon, country):
        return (f"<item><title>x</title><pubDate>Mon, 28 Dec 2026 07:25:32 GMT</pubDate><geo:Point><geo:lat>{lat}</geo:lat>"
                f"<geo:long>{lon}</geo:long></geo:Point><g:eventtype>{kind}</g:eventtype><g:eventid>{lat}</g:eventid>"
                f"<g:country>{country}</g:country></item>")
    xml = ('<rss xmlns:g="http://www.gdacs.org" xmlns:geo="http://www.w3.org/2003/01/geo/wgs84_pos#">'
           + item("WF", 7, 30, "South Sudan") + item("FL", 1, 33, "Uganda")
           + item("FL", -4, 15, "Democratic Republic of the Congo") + item("DR", 5, 55, "Somalia") + "</rss>")
    items, _ = surroundings.read_gdacs(xml.encode())
    assert [item["subtype"] for item in items] == ["flood", "drought"]


def test_google_answers_are_sorted_by_newspaper():
    def item(title, url):
        return (f"<item><title>{title}</title><link>https://news.google.com/{len(title)}</link>"
                f"<pubDate>Thu, 31 Dec 2026 10:00:00 GMT</pubDate><source url='{url}'>x</source></item>")
    xml = "<rss>" + item("One story", "https://www.monitor.co.ug") + item("Two", "https://nation.africa") \
        + item("Fake", "https://notmonitor.co.ug") + "</rss>"
    found = headlines.read_google(xml.encode(), ["monitor.co.ug", "nation.africa"], NOW)
    assert {site: [s.title for s in stories] for site, stories in found.items()} == {
        "monitor.co.ug": ["One story"], "nation.africa": ["Two"]}
    assert found["monitor.co.ug"][0].publisher == "Daily Monitor"


def test_a_missing_price_keeps_the_last_one_and_says_so(monkeypatch):
    down = set()

    def download(url, **_):
        if any(symbol in url for symbol in down):
            raise ConnectionError("429")
        return Answer({"chart": {"result": [{"meta": {"regularMarketPrice": 110},
                                             "indicators": {"quote": [{"close": [90, 100, None, 110]}]}}]}})
    monkeypatch.setattr(figures, "download", download)
    layer = figures.PriceLayer()
    layer.pause = 0
    layer.refresh()
    assert len(layer.items) == 7 and layer.items[0]["change"] == 10.0 and layer.partial == ""
    down.add("GC=F")
    layer.refresh()
    assert len(layer.items) == 7 and "Gold" in layer.partial and layer.status() == "fresh"


def test_a_silent_paper_keeps_its_older_stories(monkeypatch):
    working = [True]
    moment = datetime.now(UTC).strftime("%a, %d %b %Y %H:%M:%S GMT")

    def download(url, **_):
        if "google" in url or ("eyeradio" in url and not working[0]):
            raise ConnectionError
        return Answer(content=f"<rss><item><title>Bridge opens in Juba {url[-9:]}</title><link>{url}</link>"
                              f"<pubDate>{moment}</pubDate></item></rss>".encode())
    monkeypatch.setattr(headlines, "download", download)
    layer = headlines.HeadlineLayer()
    layer.pause = 0
    layer.refresh()
    before = len(layer.items)
    working[0] = False
    layer.refresh()
    assert len(layer.items) == before and "Eye Radio" in layer.partial and "Daily Monitor" in layer.partial
