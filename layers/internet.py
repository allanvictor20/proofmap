"""Internet cuts, and servers here that control stolen computers.

Cuts: ShadowBroker (AGPL-3.0), infrastructure.py. It asks for the world's 500
newest alerts, which leaves little room for this region, and relies on a country
that the source no longer sends. This asks for each country by name.
Servers: ShadowBroker, malware.py, with feeds first found by Osiris (MIT).
"""

import csv
import io
import ipaddress
import os
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from collectors.base import download
from collectors.region import in_east_africa
from core.places import describe_point, find_place
from layers.base import UTC, Layer, make_item, saved_json
from layers.countries import COUNTRIES, Country

IODA = "https://api.ioda.inetintel.cc.gatech.edu/v2/outages/alerts"
METHODS = {"bgp": "routes announced", "ping-slash24": "addresses that answer", "merit-nt": "background traffic",
           "gtr": "use of Google services", "gtr-norm": "use of Google services"}


def cuts_in(alerts: list[dict], country: Country, now: datetime) -> list[dict]:
    """One item for each place that is still down, or was in the last day."""
    signals: dict[tuple, list[dict]] = {}
    for alert in alerts:
        entity = alert["entity"]
        signals.setdefault((entity["type"], entity["code"], entity["name"]), []).append(alert)
    items = []
    for (kind, code, name), group in signals.items():
        worst, ongoing, since = 0, set(), None
        for method in {a["datasource"] for a in group}:
            history = sorted((a for a in group if a["datasource"] == method), key=lambda a: a["time"])
            for alert in history:
                if alert["level"] != "normal" and alert.get("historyValue"):
                    drop = round(100 * (1 - (alert.get("value") or 0) / alert["historyValue"]))
                    if drop > worst:
                        worst, since = drop, alert["time"]
            if history[-1]["level"] != "normal":
                ongoing.add(METHODS.get(method, method))
        if worst < 10:
            continue
        latitude, longitude, note = country.latitude, country.longitude, ""
        if kind == "region":
            place = find_place(name, "", country.name)
            if place and place.country == country.name:
                latitude, longitude = place.latitude, place.longitude
            else:
                note = "We could not find this area, so the mark is in the middle of the country."
        items.append(make_item(
            f"cut:{kind}:{code}", f"Internet drop in {name}", latitude, longitude,
            subtype="ongoing" if ongoing else "over", source="IODA", seen_at=datetime.fromtimestamp(since, UTC),
            url=f"https://ioda.inetintel.cc.gatech.edu/{kind}/{code}", note=note,
            details={"Country": country.name, "Biggest drop": f"{worst}%",
                     "Now": "still down" if ongoing else "back to normal",
                     "Still low": ", ".join(sorted(ongoing))}))
    return items


class InternetLayer(Layer):
    name, title, group = "internet", "Internet cuts", "Internet and cyber"
    source = "IODA, Georgia Tech"
    about = "Drops of 10% or more in the last day, in each country and its regions."
    refresh_every = timedelta(minutes=10)

    def fetch(self) -> list[dict]:
        now = datetime.now(UTC)
        window = {"from": int((now - timedelta(days=1)).timestamp()), "until": int(now.timestamp()), "limit": 500}

        def ask(country: Country) -> list[dict] | None:
            alerts = []
            try:
                for query in ({"entityType": "country", "entityCode": country.iso2},
                              {"entityType": "region", "relatedTo": f"country/{country.iso2}"}):
                    answer = download(IODA, params={**window, **query}).json()
                    alerts += answer["data"]
            except Exception:
                return None
            return cuts_in(alerts, country, now)

        with ThreadPoolExecutor(3) as pool:
            answers = dict(zip([c.name for c in COUNTRIES], pool.map(ask, COUNTRIES)))
        failed = [name for name, items in answers.items() if items is None]
        if len(failed) == len(COUNTRIES):
            raise ConnectionError("IODA did not answer for any country")
        self.looked_at = f"{len(COUNTRIES) - len(failed)} of {len(COUNTRIES)} countries"
        if failed:
            self.looked_at += f" (no answer for {', '.join(failed)})"
        return [item for items in answers.values() for item in items or []]


FEODO = "https://feodotracker.abuse.ch/downloads/ipblocklist.json"
VIRIBACK = "https://tracker.viriback.com/dump.php"
C2INTEL = "https://raw.githubusercontent.com/drb-ra/C2IntelFeeds/master/feeds/IPPortC2s-30day.csv"
WHERE_IS = "https://stat.ripe.net/data/maxmind-geo-lite/data.json"
LOOKUPS_AT_ONCE = 80


def public_address(text: str) -> str | None:
    try:
        address = ipaddress.ip_address(text.strip())
    except ValueError:
        return None
    return str(address) if address.version == 4 and address.is_global else None


def read_viriback(text: str, now: datetime) -> dict[str, dict]:
    servers = {}
    for row in csv.DictReader(io.StringIO(text)):
        address = public_address(row.get("IP") or "")
        try:
            found = datetime.strptime((row.get("FirstSeen") or "").strip(), "%d-%m-%Y").replace(tzinfo=UTC)
        except ValueError:
            continue
        if address and now - found < timedelta(days=180):
            if address not in servers or found > servers[address]["seen_at"]:
                servers[address] = {"family": (row.get("Family") or "").strip()[:60], "seen_at": found,
                                    "source": "ViriBack"}
    return servers


def read_c2intel(text: str) -> dict[str, dict]:
    servers = {}
    for line in text.splitlines():
        parts = line.split(",")
        if len(parts) >= 3 and (address := public_address(parts[0])):
            servers[address] = {"family": parts[2].strip()[:60], "seen_at": None, "source": "C2IntelFeeds"}
    return servers


class CyberLayer(Layer):
    name, title, group = "cyber", "Hacking control servers", "Internet and cyber"
    source = "abuse.ch, ViriBack and C2IntelFeeds"
    about = ("Servers in East Africa that researchers list as controlling hacked computers. Their owners are often "
             "victims too. Marks show the town where the network is registered, not a street.")
    refresh_every = timedelta(minutes=30)

    def fetch(self) -> list[dict]:
        now = datetime.now(UTC)
        servers: dict[str, dict] = {}
        failures = []
        for read in (
            lambda: read_c2intel(download(C2INTEL).text),
            lambda: read_viriback(download(VIRIBACK).text, now),
            lambda: {r["ip_address"]: {"family": r.get("malware"), "seen_at": None, "source": "abuse.ch"}
                     for r in download(FEODO).json()},
        ):
            try:
                servers.update(read())
            except Exception as error:
                failures.append(error)
        if len(failures) == 3:
            raise failures[0]
        places = saved_json("addresses", timedelta(days=3650), dict)
        unknown = [address for address in servers if address not in places][:LOOKUPS_AT_ONCE]

        def locate(address: str) -> tuple[str, list | None]:
            try:
                answer = download(WHERE_IS, params={"resource": address, "sourceapp": "proofmap"}).json()
                spot = answer["data"]["located_resources"][0]["locations"][0]
                return address, [spot["latitude"], spot["longitude"], spot.get("city") or "", spot.get("country") or ""]
            except (LookupError, TypeError):
                return address, []
            except Exception:
                return address, None  # ask again next time

        with ThreadPoolExecutor(4) as pool:
            for address, place in pool.map(locate, unknown):
                if place is not None:
                    places[address] = place
        if unknown:
            saved_json("addresses", timedelta(0), lambda: places)
        known = [address for address in servers if address in places]
        self.refresh_every = timedelta(minutes=30 if len(known) == len(servers) else 2)
        self.looked_at = f"{len(known)} of {len(servers)} listed servers, worldwide"
        items = []
        for address in known:
            place = places[address]
            if place and place[0] is not None and in_east_africa(place[0], place[1]):
                server = servers[address]
                items.append(make_item(
                    f"server:{address}", f"{server['family'] or 'Unknown'} control server", place[0], place[1],
                    subtype="server", seen_at=server["seen_at"], source=server["source"],
                    url=f"https://stat.ripe.net/{address}",
                    details={"Address": address, "Software": server["family"],
                             "Near": describe_point(place[0], place[1])}))
        return items


class RadarLayer(Layer):
    name, title, group = "outages", "Confirmed outages and shutdowns", "Internet and cyber"
    source = "Cloudflare Radar"
    about = "Outages that people at Cloudflare checked, with the cause, such as a government order or a cut cable."
    refresh_every = timedelta(minutes=30)
    key, key_url = "CLOUDFLARE_API_TOKEN", "https://dash.cloudflare.com/profile/api-tokens"

    def fetch(self) -> list[dict]:
        answer = download("https://api.cloudflare.com/client/v4/radar/annotations/outages",
                          params={"limit": 200, "dateRange": "90d", "format": "json"},
                          extra_headers={"Authorization": f"Bearer {os.environ[self.key]}"}).json()
        outages = answer["result"]["annotations"]
        self.looked_at = f"{len(outages)} outages worldwide in 90 days"
        items = []
        for outage in outages:
            for country in COUNTRIES:
                if country.iso2 in (outage.get("locations") or []):
                    reason = outage.get("outage") or {}
                    items.append(make_item(
                        f"outage:{outage.get('id')}:{country.iso2}", f"Internet outage in {country.name}",
                        country.latitude, country.longitude, subtype="over" if outage.get("endDate") else "ongoing",
                        seen_at=datetime.fromisoformat(outage["startDate"].replace("Z", "+00:00")), source=self.source,
                        url=outage.get("linkedUrl"), note=outage.get("description") or "",
                        details={"Cause": str(reason.get("outageCause") or "").replace("_", " ").lower(),
                                 "Extent": str(reason.get("outageType") or "").replace("_", " ").lower(),
                                 "Ended": outage.get("endDate") or "not yet", "Area": outage.get("scope")}))
        return items
