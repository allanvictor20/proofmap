"""Air quality, disaster alerts, airports, radio, television and displaced people."""

import csv
import io
import json
import re
from datetime import datetime, timedelta
from email.utils import parsedate_to_datetime

from defusedxml import ElementTree

from collectors.base import download
from collectors.region import EAST, NORTH, SOUTH, WEST, in_east_africa
from collectors.weather import choose_towns
from core.places import describe_point
from layers.base import UTC, Layer, make_item, saved_json
from layers.countries import BY_ISO3, COUNTRIES

AIR_BANDS = [(50, "good"), (100, "moderate"), (150, "unhealthy for some"), (200, "unhealthy"),
             (300, "very unhealthy"), (10_000, "hazardous")]


class AirLayer(Layer):
    """The idea is from Osiris, whose source now needs a key. This one does not."""

    name, title, group = "air", "Air quality", "Nature and health"
    source = "Copernicus (CAMS), through Open-Meteo"
    about = "Worked out by a weather model for 100 towns, not measured on the street."
    refresh_every = timedelta(hours=1)

    def fetch(self) -> list[dict]:
        towns = choose_towns()
        answers = download("https://air-quality-api.open-meteo.com/v1/air-quality", params={
            "latitude": ",".join(str(t.latitude) for t in towns),
            "longitude": ",".join(str(t.longitude) for t in towns),
            "current": "us_aqi,pm2_5,pm10", "timezone": "UTC"}).json()
        if len(answers) != len(towns):
            raise ValueError("the answer does not match the towns we asked about")
        self.looked_at = f"{len(towns)} towns"
        items = []
        for town, answer in zip(towns, answers):
            now = answer["current"]
            index = now.get("us_aqi")
            if index is None:
                continue
            band = next(name for limit, name in AIR_BANDS if index <= limit)
            items.append(make_item(
                f"air:{town.name}:{town.country}", f"{town.name}: air is {band}", town.latitude, town.longitude,
                subtype=band, source=self.source, seen_at=datetime.fromisoformat(now["time"]).replace(tzinfo=UTC),
                details={"Index (0 is clean, 500 is worst)": round(index), "Fine dust (PM2.5)": f"{now['pm2_5']} µg/m³",
                         "Coarse dust (PM10)": f"{now['pm10']} µg/m³", "Country": town.country}))
        return items


GDACS_KINDS = {"EQ": "earthquake", "TC": "cyclone", "FL": "flood", "VO": "volcano", "DR": "drought", "WF": "wildfire",
               "TS": "tsunami"}


def read_gdacs(xml: bytes) -> tuple[list[dict], int]:
    spaces = {"g": "http://www.gdacs.org", "geo": "http://www.w3.org/2003/01/geo/wgs84_pos#"}
    rows = list(ElementTree.fromstring(xml).iter("item"))
    items = []
    for row in rows:
        def text(path: str) -> str:
            return (row.findtext(path, "", spaces) or "").strip()
        try:
            latitude, longitude = float(text(".//geo:lat")), float(text(".//geo:long"))
        except ValueError:
            continue
        kind = GDACS_KINDS.get(text("g:eventtype"), "disaster")
        ours = any(country.name in text("g:country") for country in COUNTRIES)
        # A drought covers several countries, so its middle can be outside the region.
        if not in_east_africa(latitude, longitude) and not (kind == "drought" and ours):
            continue
        if kind == "wildfire":
            continue  # hundreds of them, from the same satellites as our own fires
        items.append(make_item(
            f"gdacs:{text('g:eventtype')}{text('g:eventid')}", text("title"), latitude, longitude, subtype=kind,
            source="GDACS", url=text("link"), seen_at=parsedate_to_datetime(text("pubDate")),
            details={"Kind": kind, "Alert level": text("g:alertlevel").lower(), "Size": text("g:severity"),
                     "People exposed": text("g:population"), "Countries": text("g:country"),
                     "Still going on": "yes" if text("g:iscurrent") == "true" else "no"}))
    return items, len(rows)


class DisasterLayer(Layer):
    name, title, group = "disasters", "Disaster alerts", "Nature and health"
    source = "GDACS (United Nations and European Union) and NASA EONET"
    about = ("Droughts, cyclones, floods and other disasters, as rated by the services that aid agencies use. "
             "Their wildfire notices are left out, because the Events tab has the same fires.")
    refresh_every = timedelta(minutes=30)

    def fetch(self) -> list[dict]:
        items, looked, failures = [], 0, []
        try:
            items, looked = read_gdacs(download("https://www.gdacs.org/xml/rss.xml").content)
        except Exception as error:
            failures.append(error)
        try:
            events = download("https://eonet.gsfc.nasa.gov/api/v3/events", params={
                "status": "open", "limit": 200, "bbox": f"{WEST},{NORTH},{EAST},{SOUTH}"}).json()["events"]
            looked += len(events)
            for event in events:
                spot = event["geometry"][-1]
                if spot["type"] != "Point" or not in_east_africa(spot["coordinates"][1], spot["coordinates"][0]):
                    continue
                if event["categories"][0]["id"] == "wildfires":
                    continue
                longitude, latitude = spot["coordinates"]
                items.append(make_item(
                    f"eonet:{event['id']}", event["title"], latitude, longitude,
                    subtype=event["categories"][0]["title"].lower(), source="NASA EONET",
                    url=(event.get("sources") or [{}])[0].get("url"),
                    seen_at=datetime.fromisoformat(spot["date"].replace("Z", "+00:00")),
                    details={"Kind": event["categories"][0]["title"], "Near": describe_point(latitude, longitude)}))
        except Exception as error:
            failures.append(error)
        if len(failures) == 2:
            raise failures[0]
        self.looked_at = f"{looked} alerts"
        self.partial = "one of the two services did not answer" if failures else ""
        return items


class AirportLayer(Layer):
    name, title, group = "airports", "Airports and airstrips", "Infrastructure"
    source = "OurAirports"
    about = "Large and medium airports, and small ones with regular flights."
    refresh_every = timedelta(days=7)

    def fetch(self) -> list[dict]:
        rows = saved_json("airports", timedelta(days=30), self._download)
        self.looked_at = f"{len(rows)} airports in the region"
        return [make_item(f"airport:{r['ident']}", r["name"], float(r["latitude_deg"]), float(r["longitude_deg"]),
                          subtype=r["type"].replace("_", " "), source=self.source,
                          url=r["wikipedia_link"] or f"https://ourairports.com/airports/{r['ident']}/",
                          details={"Town": r["municipality"], "Codes": " / ".join(filter(None, (r["iata_code"], r["ident"]))),
                                   "Regular flights": r["scheduled_service"]}) for r in rows]

    @staticmethod
    def _download() -> list[dict]:
        text = download("https://davidmegginson.github.io/ourairports-data/airports.csv", timeout=90).text
        rows = [r for r in csv.DictReader(io.StringIO(text))
                if in_east_africa(float(r["latitude_deg"]), float(r["longitude_deg"]))
                and (r["type"] in ("large_airport", "medium_airport")
                     or (r["type"] == "small_airport" and r["scheduled_service"] == "yes"))]
        if not rows:
            raise ValueError("the list has no airports here")
        return rows


class ReceiverLayer(Layer):
    """Adapted from ShadowBroker (AGPL-3.0): kiwisdr_fetcher.py and satnogs_fetcher.py."""

    name, title, group = "receivers", "Radio receivers to tune", "Listen and watch"
    source = "KiwiSDR and SatNOGS"
    about = "Public radio receivers you can control from a web page, and ground stations that listen to satellites."
    refresh_every = timedelta(hours=12)

    def fetch(self) -> list[dict]:
        items, failures, looked = [], [], 0
        try:
            text = download("http://rx.linkfanel.net/kiwisdr_com.js").text
            rows = read_kiwi(text)
            looked += len(rows)
            for row in rows:
                spot = re.search(r"\(\s*(-?[\d.]+)\s*,\s*(-?[\d.]+)\s*\)", str(row.get("gps")))
                if not spot or str(row.get("offline")).lower() == "yes":
                    continue
                latitude, longitude = float(spot[1]), float(spot[2])
                if in_east_africa(latitude, longitude):
                    items.append(make_item(
                        f"kiwi:{row.get('url')}", row.get("name") or "Radio receiver", latitude, longitude,
                        subtype="receiver", url=row.get("url"), source="KiwiSDR",
                        details={"Aerial": row.get("antenna"), "Place": row.get("loc"),
                                 "In use": f"{row.get('users')} of {row.get('users_max')} places"}))
        except Exception as error:
            failures.append(error)
        try:
            rows = download("https://network.satnogs.org/api/stations/?format=json", timeout=60).json()
            rows = rows.get("results", []) if isinstance(rows, dict) else rows
            looked += len(rows)
            for row in rows:
                if row.get("lat") is not None and in_east_africa(float(row["lat"]), float(row["lng"])):
                    items.append(make_item(
                        f"satnogs:{row['id']}", row["name"], float(row["lat"]), float(row["lng"]), subtype="ground station",
                        url=f"https://network.satnogs.org/stations/{row['id']}/", source="SatNOGS",
                        details={"State": row.get("status"), "Satellite passes recorded": row.get("observations")}))
        except Exception as error:
            failures.append(error)
        if len(failures) == 2:
            raise failures[0]
        self.looked_at = f"{looked:,} stations worldwide"
        return items


def read_kiwi(text: str) -> list[dict]:
    """The list is written as JavaScript, which is close to JSON but not the same."""
    body = re.sub(r"^\s*//.*$", "", text, flags=re.MULTILINE)
    body = body[body.index("["):body.rindex("]") + 1]
    return json.loads(re.sub(r",(\s*[\]}])", r"\1", body))


class RadioLayer(Layer):
    name, title, group = "radio", "Radio stations", "Listen and watch"
    source = "Radio Browser"
    about = "Local stations you can play here. Those with no exact place are put near the middle of their country."
    refresh_every = timedelta(hours=12)

    def fetch(self) -> list[dict]:
        items, failures = [], []
        for country in COUNTRIES:
            try:
                rows = download("https://all.api.radio-browser.info/json/stations/search", params={
                    "countrycode": country.iso2, "hidebroken": "true", "order": "votes", "reverse": "true",
                    "limit": 40}).json()
            except Exception as error:
                failures.append(error)
                continue
            for row in rows:
                latitude, longitude = row.get("geo_lat"), row.get("geo_long")
                placed = latitude is not None and longitude is not None and in_east_africa(latitude, longitude)
                if not placed:
                    latitude, longitude = country.latitude, country.longitude
                items.append(make_item(
                    f"radio:{row['stationuuid']}", (row["name"] or "Radio station").strip()[:80], latitude, longitude,
                    subtype="station", url=row.get("homepage"), stream=row.get("url_resolved") or row.get("url"),
                    source=self.source, note="" if placed else "Its exact place is not known.",
                    details={"Country": country.name, "Language": row.get("language"),
                             "Plays": (row.get("tags") or "").replace(",", ", ")[:80]}))
        if len(failures) == len(COUNTRIES):
            raise failures[0]
        self.looked_at = f"{len(COUNTRIES) - len(failures)} countries"
        self.partial = f"{len(failures)} countries did not answer" if failures else ""
        return items


class DisplacedLayer(Layer):
    """Adapted from World Monitor (AGPL-3.0): seed-displacement-summary.mjs."""

    name, title, group = "displaced", "Displaced people", "Nature and health"
    source = "UNHCR"
    about = "Refugees and people who fled within their own country. UNHCR updates these figures about twice a year."
    refresh_every = timedelta(days=1)

    def fetch(self) -> list[dict]:
        year = datetime.now(UTC).year
        for candidate in (year, year - 1, year - 2):
            rows = download("https://api.unhcr.org/population/v1/population/", params={
                "year": candidate, "limit": 10_000, "coo_all": "true", "coa": ",".join(BY_ISO3)}).json()["items"]
            totals: dict[str, dict] = {}
            for row in rows:
                if row.get("coa_iso") not in BY_ISO3:
                    continue
                total = totals.setdefault(row["coa_iso"], {"refugees": 0, "asylum": 0, "idps": 0, "from": {}})
                refugees = number_of(row.get("refugees"))
                total["refugees"] += refugees
                total["asylum"] += number_of(row.get("asylum_seekers"))
                total["idps"] += number_of(row.get("idps"))
                if refugees:
                    origin = row.get("coo_name") or "unknown"
                    total["from"][origin] = total["from"].get(origin, 0) + refugees
            if totals:
                break
        else:
            raise ValueError("UNHCR sent no figures for the last three years")
        self.looked_at = f"figures for {candidate}"
        items = []
        for code, total in totals.items():
            country = BY_ISO3[code]
            everyone = total["refugees"] + total["asylum"] + total["idps"]
            if not everyone:
                continue
            origins = sorted(total["from"].items(), key=lambda pair: -pair[1])[:3]
            items.append(make_item(
                f"displaced:{code}", f"{country.name}: {everyone:,} displaced people", country.latitude, country.longitude,
                subtype="displaced", source=self.source,
                url=f"https://data.unhcr.org/en/country/{code.lower()}",
                details={"Refugees": f"{total['refugees']:,}", "Asking for asylum": f"{total['asylum']:,}",
                         "Fled inside the country": f"{total['idps']:,}",
                         "Refugees mostly from": ", ".join(f"{name} ({count:,})" for name, count in origins),
                         "Year": candidate}))
        return items


def number_of(value) -> int:
    """UNHCR writes "-" for none, and "5" to hide very small numbers."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return 0
